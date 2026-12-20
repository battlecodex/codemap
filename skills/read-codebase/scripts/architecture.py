"""Two read-only projections of validated snapshot facts, with shared display rows."""
from collections import Counter, defaultdict

import snapshot_store as store


MAX_NODES = 30
MAX_LINKS = 60
KINDS = ("imports", "reexports", "calls")


def safe(text):
    """Keep data out of Mermaid syntax, directives, Markdown and HTML."""
    return "".join(c if c.isalnum() or c in " ./_-" else f"+{ord(c):04X}+" for c in text)


def group(path):
    return path.split("/", 1)[0] + "/" if "/" in path else "."


def example(edge, path, proofs):
    # Prefer the actual source site over evidence from an alias or destination.
    sites = [i for i in edge["evidence"] if proofs[i]["path"] == path]
    if edge.get("kind") == "calls":
        sites = [i for i in sites if proofs[i].get("role") == "call"]
    return min(sites or edge["evidence"], key=lambda i: (proofs[i]["lines"], i))


def projection(graph, nodes, proofs, system):
    prefix = "D" if system else "M"
    by_module = {n["module"]: n for n in nodes.values() if n["kind"] == "module"}
    store.require(len(by_module) == sum(n["kind"] == "module" for n in nodes.values()))
    paths = {path: group(path) if system else path for path in sorted(by_module)}
    store.require(all(n["module"] in paths for n in nodes.values()))
    owners = {i: paths[n["module"]] for i, n in nodes.items()}
    members = Counter(paths.values())
    names = sorted(members)[:MAX_NODES]
    rows = {path: dict(id=f"{prefix}{i}", path=path, modules=members[path], internal=0,
                       unresolved=0, examples={}) for i, path in enumerate(names, 1)}
    for path, name in paths.items():
        if name in rows:
            rows[name]["examples"].setdefault("module", by_module[path]["evidence"][0])
    for item in graph["unresolved"]:
        row = rows.get(owners[item["source"]])
        if row:
            row["unresolved"] += 1
            if "unknown" not in row["examples"]:
                row["examples"]["unknown"] = example(item, nodes[item["source"]]["module"], proofs)

    pairs = set()
    counts = defaultdict(Counter)
    examples = defaultdict(dict)
    for edge in graph["edges"]:
        kind = edge["kind"]
        if kind == "declares":
            continue
        store.require(kind in KINDS and edge["status"] == "INFERRED")
        src, dst = owners[edge["source"]], owners[edge["target"]]
        if src == dst:
            if src in rows:
                row = rows[src]
                row["internal"] += 1
                if "internal" not in row["examples"]:
                    row["examples"]["internal"] = example(edge, nodes[edge["source"]]["module"], proofs)
            continue
        pair = (src, dst)
        pairs.add(pair)
        if src in rows and dst in rows:
            counts[pair][kind] += 1
            if kind not in examples[pair]:
                examples[pair][kind] = example(edge, nodes[edge["source"]]["module"], proofs)

    for row in rows.values():
        label = safe(row["path"])
        if len(label) > 72:
            label = label[:30] + "..." + label[-39:]
            row["shortened"] = True
        parts = [row["id"], label]
        if system:
            parts.append(f"{row['modules']} module" + ("s" if row["modules"] != 1 else ""))
        if row["internal"]:
            parts.append(f"{row['internal']} internal")
        if row["unresolved"]:
            parts.append(f"{row['unresolved']} unknown")
        row["label"] = " · ".join(parts)

    links = []
    for pair in sorted(counts)[:MAX_LINKS]:
        label = ", ".join(f"{k} {counts[pair][k]}" for k in KINDS if counts[pair][k])
        links.append(dict(source=rows[pair[0]]["id"], target=rows[pair[1]]["id"],
                          counts=dict(counts[pair]), status="INFERRED", label=label,
                          examples=examples[pair]))
    return dict(nodes=list(rows.values()), links=links, totals=dict(nodes=len(members), links=len(pairs)),
                truncated=len(rows) < len(members) or len(links) < len(pairs))


def render(view, snapshot, title, refs):
    def examples(row):
        return ", ".join(f"{kind} {refs[key]}" for kind, key in sorted(row["examples"].items()))

    if not view["nodes"]:
        view.update(mermaid=None, table="No modules in this structural graph.")
        return
    chart = ["flowchart LR", f"  accTitle: {title} dependencies at {snapshot}"]
    table = ["| ID | Node | Evidence samples |", "|---|---|---|"]
    for row in view["nodes"]:
        chart.append(f'  {row["id"]}["{row["label"]}"]')
        table.append(f'| {row["id"]} | `{row["label"]}` | {examples(row)} |')
    if view["links"]:
        table.extend(["", "| From | To | Inferred dependencies | Evidence samples |", "|---|---|---|---|"])
    else:
        table.extend(["", "No links between the displayed nodes."])
    for row in view["links"]:
        chart.append(f'  {row["source"]} -->|"{row["label"]}"| {row["target"]}')
        table.append(f'| {row["source"]} | {row["target"]} | `{row["label"]}` | {examples(row)} |')
    view.update(mermaid="\n".join(chart), table="\n".join(table))


def project_views(data, graph, nodes, proofs):
    views = {key: projection(graph, nodes, proofs, key == "system") for key in ("system", "modules")}
    ids = {i for v in views.values() for row in v["nodes"] + v["links"] for i in row["examples"].values()}
    evidence = sorted((proofs[i] for i in ids), key=lambda p: (p["path"], p["lines"], p["id"]))
    refs = {p["id"]: f"P{i}" for i, p in enumerate(evidence, 1)}
    for key, view in views.items():
        render(view, data["snapshot"], "System" if key == "system" else "Module", refs)
    data.update(views=views, evidence=evidence, truncated=any(v["truncated"] for v in views.values()))
    data["limitations"].extend([
        "System groups use top-level folders. The dot groups root files. Modules are parsed files.",
        "Arrows count INFERRED graph edges to final resolved targets. "
        "Internal counts dependencies within a node. Unknown counts unresolved records. "
        "Declarations and unknown targets have no arrows.",
        "Evidence is sampled. Use graph export at this snapshot for all bindings and sites.",
    ])
    return data


def markdown_lines(data):
    lines = ["", f"- Selected snapshot · {data['snapshot']} on `{safe(data['lane'])}`",
             f"- Active on `{safe(data['current_lane'])}` · {data['active'] or 'none'}",
             f"- Project · {safe(data['project'])}", f"- Graph SHA-256 · {safe(data['graph_hash'])}", ""]
    if "viewer" in data:
        lines.extend([f"- Offline viewer · `{data['viewer']}`", ""])
    lines.extend("- " + note for note in data["limitations"])
    for key, view in data["views"].items():
        lines.extend(["", "## " + key.title(), ""])
        if view["truncated"]:
            lines.extend([f"Preview · {len(view['nodes'])} of {view['totals']['nodes']} nodes and "
                          f"{len(view['links'])} of {view['totals']['links']} links.", ""])
        if view["mermaid"]:
            lines.extend(["```mermaid", view["mermaid"], "```", ""])
        lines.append(view["table"])
    if data["evidence"]:
        lines.extend(["", "## Evidence · " + data["snapshot"], "",
                      "Historical locations. Labels may be shortened. Special characters use +hex+.", "",
                      "| Ref | Path | Lines | Symbol |", "|---|---|---|---|"])
        module_refs = {n["examples"]["module"] for v in data["views"].values() for n in v["nodes"]}
        for i, p in enumerate(data["evidence"], 1):
            start, end = p["lines"]
            location = f"L{start}" if start == end else f"L{start}–{end}"
            if p["id"] in module_refs:
                symbol = "module"
            elif p["symbol"] == p["path"]:
                symbol = "unnamed call" if p.get("role") == "call" else "unnamed"
            else:
                symbol = safe(p["symbol"][:120]) + ("..." if len(p["symbol"]) > 120 else "")
            lines.append(f"| P{i} | `{safe(p['path'])}` | {location} | `{symbol}` |")
    return lines
