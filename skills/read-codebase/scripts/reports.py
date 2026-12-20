"""Markdown summaries and opt-in external exports, never inside the target."""
from collections import Counter
from html import escape
import json
import re

import snapshot_store as store
from inventory import link


def literal(value):
    """Render repository-controlled names as inert text, even inside lists."""
    text = escape(" ".join(str(value).splitlines()), quote=False)
    return re.sub(r"([\\`*_[\]{}()|!~])", r"\\\1", text)


def counts(values):
    return ", ".join(f"{literal(k)} ({v})" for k, v in sorted(values.items())) or "none"


def dependency_summary(graph):
    nodes = {n["id"]: n for n in graph["nodes"]}
    imports = [b for b in graph["imports"] if "target" in b]
    exports = [b for b in graph["exports"] if "target" in b]
    reasons = Counter(u["reason"] for u in graph["unresolved"])
    lines = ["", "### Local dependencies", "",
             f"- Resolved imports · {len(imports)} of {len(graph['imports'])}",
             f"- Resolved re-exports · {len(exports)}",
             f"- Unresolved by reason · {counts(reasons)}",
             f"- Module cycle groups · {len(graph['cycles'])}"]
    for group in graph["cycles"][:10]:
        paths = sorted(nodes[i]["module"] for i in group)
        lines.append("- Cycle group · " + ", ".join(map(literal, paths)))
    if imports or exports:
        lines += ["", "Inferred local targets (first 30)", ""]
        for binding in (imports + exports)[:30]:
            src = nodes[binding["source"]]["module"]
            target = nodes[binding["target"]]
            symbol = "" if target["kind"] == "module" else " · " + literal(target["name"])
            alias = binding["alias"] or binding["module"]
            lines.append(f"- {literal(src)} · {literal(alias)} → {literal(target['module'])}{symbol}")
    return lines


def structural_summary(data):
    analysis = data["analysis"]
    lines = ["", "## Structural analysis", "",
             f"- Parsed files · {analysis['parsed']}",
             f"- Unsupported by parser · {counts(analysis['unsupported'])}",
             f"- Errors · {len(analysis['errors'])}"]
    for error in analysis["errors"][:30]:
        location = literal(error["path"])
        if error["line"]:
            location += f" L{error['line']}"
        lines.append(f"- {location} · {error['code']}")
    graph = data.get("graph")
    if graph:
        lines += [f"- {k.title()} · {len(graph[k])}" for k in ("nodes", "edges", "imports", "exports", "unresolved")]
        lines += dependency_summary(graph)
        evidence = {item["id"]: item for item in graph["evidence"]}
        declarations = [n for n in graph["nodes"] if n["kind"] != "module"]
        if declarations:
            lines += ["", "### Declarations (first 30)", ""]
            def location(node):
                proof = evidence[node["evidence"][0]]
                return proof["path"], proof["lines"], node["name"]
            for node in sorted(declarations, key=location)[:30]:
                path, (start, end), name = location(node)
                lines.append(f"- {literal(path)} L{start}–{end} · {node['kind']} · {literal(name)}")
    return lines


def graph_markdown(data):
    lines = ["", f"- Snapshot · {literal(data['snapshot'])}", f"- View · {data['mode']}",
             f"- Graph SHA-256 · {literal(data['graph_hash'])}", f"- Snapshot totals · {counts(data['totals'])}"]
    if data["mode"] == "export":
        lines.append("- Export · " + literal(data.get("saved", "Choose JSON for the full graph.")))
    else:
        nodes = {n["id"]: n for n in data["nodes"]}
        if data.get("matches") is not None:
            lines.append(f"- Matches · {data['matches']}")
        if data["mode"] == "path":
            lines.append(f"- Maximum depth · {data['depth']}")
            if data["path"] is None:
                lines.append("- No path found within the search limits.")
            else:
                lines.append("- Path · " + " → ".join(literal(nodes[i]["name"]) for i in data["path"]))
        if data["truncated"] or data["unresolved_truncated"]:
            lines.append("- Some results or traversal steps were omitted by limits.")
        lines += ["", "## Nodes", ""]
        for n in nodes.values():
            lines.append(f"- {literal(n['module'])} · {literal(n['name'])} · {literal(n['id'])}")
        if data["edges"]:
            lines += ["", "## Edges", ""]
            for edge in data["edges"]:
                src, dst = nodes[edge["source"]], nodes[edge["target"]]
                lines.append(f"- {literal(src['name'])} → {literal(dst['name'])} · "
                             f"{literal(edge['kind'])} · {literal(edge['status'])}")
        if data["unresolved"]:
            lines += ["", "Unresolved in view · " + counts(Counter(u["reason"] for u in data["unresolved"]))]
        if data["evidence"]:
            lines += ["", "## Evidence", ""]
            for proof in sorted(data["evidence"], key=lambda p: (p["path"], p["lines"])):
                start, end = proof["lines"]
                role = "call · " if proof.get("role") == "call" else ""
                lines.append(f"- {literal(proof['path'])} L{start}–{end} · {role}{literal(proof['symbol'])}")
    return lines + ["", "## Limitations", ""] + ["- " + note for note in data["limitations"]]


def architecture_summary(summary):
    if summary is None:
        return "unavailable"
    return (f"Nodes · {counts(summary['nodes'])}. Edges · {counts(summary['edges'])}. "
            f"Evidence only · {summary['evidence_changes']}")


def version_markdown(action, data):
    if action == "history":
        lines = ["", "## Published versions", ""]
        for row in data["versions"]:
            lines += [f"### {row['snapshot']} · {literal(row['lane'])} · {literal(row['utc'])}", "",
                      f"- Parent · {row['parent'] or 'none'}",
                      f"- Run · {literal(row['requested'])} ({literal(row['actual'])})",
                      f"- Coverage · {row['coverage']['parsed']} files · {literal(row['profile'] or 'legacy')}",
                      f"- Files · {row['summary']}" + (f" · {counts(row['changes'])}" if row["changes"] else ""),
                      f"- Architecture · {architecture_summary(row['architecture'])}", ""]
            if row["reason"]:
                lines += [f"- Full scan reason · {literal(row['reason'])}", ""]
        if not data["versions"]:
            lines.append("No published snapshots.")
        return lines
    if action == "show":
        m, graph = data["manifest"], data["graph"]
        lines = ["", f"## Historical snapshot {m['snapshot']}", "",
                 f"- Snapshot lane · {literal(m['lane'])}", f"- Parent · {m['parent'] or 'none'}",
                 f"- Profile · {literal(m['profile']['depth'])}", f"- Graph SHA-256 · {m['graph_hash']}",
                 f"- Nodes · {len(graph['nodes'])}. Edges · {len(graph['edges'])}",
                 "", f"### Files · {len(m['files'])}", ""]
        lines.extend(f"- {literal(f['path'])}" for f in m["files"][:30])
        if graph["evidence"]:
            lines += ["", "### Historical evidence", ""]
            for e in sorted(graph["evidence"], key=lambda e: (e["path"], e["lines"]))[:30]:
                lines.append(f"- {literal(e['path'])} L{e['lines'][0]}–{e['lines'][1]} · {literal(e['symbol'])}")
        return lines + ["", "Preview limited to 30 per list. JSON contains the full manifest and saved graph."]
    lines = ["", f"## {data['from']} → {data['to']} · {data['compatibility']}", "",
             f"- Lanes · {literal(data['from_lane'])} → {literal(data['to_lane'])}"]
    if "viewer" in data:
        lines.append(f"- Offline comparison · `{data['viewer']}`")
    if data["reasons"]:
        lines.append("- Reasons · " + ", ".join(data["reasons"]))
    lines += ["", f"### File changes · {len(data['files'])}", ""]
    for item in data["files"][:30]:
        label = literal(item["key"])
        if item["kind"] == "renamed":
            label += " → " + literal(item["after"]["path"])
        lines.append(f"- {item['kind']} · {label}")
    lines += ["", "### Architecture changes", "", architecture_summary(data["architecture"])]
    # Declaration links repeat the corresponding symbol rows in a short report.
    visible = [item for item in data["structure"] or []
               if (item["before"] or item["after"])["kind"] != "declares"]
    for item in visible[:30]:
        fact = item["before"] or item["after"]
        if item["entity"] == "nodes":
            name = f"{literal(fact['module'])} L{item['line']}"
            if fact["kind"] != "module":
                name += " · " + literal(fact["name"])
        else:
            labels = []
            for side in ("source", "target"):
                path, symbol = item[side + "_module"], item[side + "_name"]
                labels.append(literal(path if symbol == path else path + "::" + symbol))
            name = " → ".join(labels)
        lines.append(f"- {item['kind']} · {literal(fact['kind'])} · {name}")
    if len(visible) < len(data["structure"] or []):
        lines.append("- Declaration links are included in edge totals and detailed in JSON.")
    if data["impact"] is not None:
        lines += ["", "### Potential impact", ""]
        for item in data["impact"][:30]:
            lines.append(f"- {item['snapshot']} · " + " → ".join(map(literal, item["path"])))
        if not data["impact"]:
            lines.append("No dependent modules identified.")
    return lines + ["", "### Limits", "", "- Markdown previews up to 30 entries per list."] + [
        "- " + message for message in data["limits"]]


def markdown(response):
    action = response["operation"] or "request"
    lines = [f"# Read Codebase · {action}", "", f"Result · **{response['status']}**"]
    for diagnostic in response["diagnostics"]:
        lines += ["", f"**{diagnostic['code']}** — {diagnostic['message']}"]
    data = response["data"]
    if not data:
        return "\n".join(lines) + "\n"

    if action == "index" or "reports" in data:
        from onboarding import markdown as index_markdown
        return index_markdown(response, literal)
    if action in ("ask", "verify"):
        from evidence_report import render
        return "\n".join(lines + render(action, data, literal)) + "\n"
    if action == "impact":
        from impact_report import render
        return "\n".join(lines + render(data, literal)) + "\n"
    if action == "flow":
        from flow_report import render
        return "\n".join(lines + render(data, literal)) + "\n"
    if action == "layers":
        from layers import markdown_lines
        return "\n".join(lines + markdown_lines(data, literal)) + "\n"
    if action == "events":
        from events import markdown_lines
        return "\n".join(lines + markdown_lines(data, literal)) + "\n"
    if action == "database":
        from database import markdown_lines
        return "\n".join(lines + markdown_lines(data, literal)) + "\n"
    if action == "backend":
        from backend import markdown_lines
        return "\n".join(lines + markdown_lines(data, literal)) + "\n"
    if action == "frontend":
        from frontend import markdown_lines
        return "\n".join(lines + markdown_lines(data, literal)) + "\n"
    if action == "architecture":
        from architecture import markdown_lines
        return "\n".join(lines + markdown_lines(data)) + "\n"
    run = data.get("run")
    info = run or data
    lines += ["", f"- Project · {info['project']}", f"- Lane · {literal(info['lane'])}",
              f"- Active snapshot · {info['active'] or 'none'}"]
    if action == "graph":
        return "\n".join(lines + graph_markdown(data)) + "\n"
    if action in ("history", "show", "diff"):
        return "\n".join(lines + version_markdown(action, data)) + "\n"
    if run:
        lines += [f"- Run · {run['run']} ({run['actual']}, {run['metrics']['ms']} ms)",
                  f"- Created · {run['snapshot'] or 'no snapshot'}",
                  f"- Previous active · {run['base'] or 'none'}"]
    else:
        lines += [f"- Index health · {data['health']}", f"- Freshness · {data['freshness']}",
                  f"- Last recorded run · {literal(data['last_run'] or 'none')}"]
        if data["last_run"]:
            lines.append(f"- Last result · {data['last_status']} ({data['last_ms']} ms)")
        if data["scope"]:
            scope = data["scope"]
            lines.append(f"- Active profile · {literal(data['profile'])}")
            lines.append(f"- Scope · {literal(scope['policy'])}, {scope['max_bytes']} bytes per file")

    details = data.get("manifest", data)
    if "manifest_hash" in details:
        lines.append(f"- Manifest SHA-256 · {details['manifest_hash']}")
    if run and run["requested"] in ("read", "update", "deep") and "summary" in data:
        lines.append(f"- File comparison · {data['summary']}")
        if data.get("changes") is not None:
            lines.append(f"- Compared with parent · {counts(data['changes'])}")
        elif data["summary"] == "profile_changed":
            lines.append("- Scope or analysis settings changed. File counts are not comparable.")
            lines.append(f"- Comparison skipped · {data['comparison_reason']}")
        if run["reason"]:
            lines.append(f"- Full scan reason · {run['reason']}")
        delta = data.get("delta")
        if delta:
            lines.append(f"- Renamed by unique content · {len(delta['renamed'])} (included in added and removed)")
            for pair in delta["renamed"][:10]:
                lines.append(f"  - {literal(pair['before'])} → {literal(pair['after'])}")
            if delta["ambiguous"]:
                lines.append(f"- Ambiguous content groups · {len(delta['ambiguous'])}. Kept as additions and removals.")
            if delta["affected"] is not None:
                lines.append(f"- Potentially affected unchanged modules · {len(delta['affected'])}")
                lines.extend(f"  - {literal(p)}" for p in delta["affected"][:10])
            if len(delta["renamed"]) > 10 or len(delta["affected"] or []) > 10:
                lines.append("- Preview limited to 10 per list. See JSON for all paths.")
        if data.get("architecture") is not None:
            lines += ["", "## Architecture changes", "", architecture_summary(data["architecture"])]
        if action == "update":
            lines.append(f"- Newly parsed · {run['metrics']['parsed']}. Reused · {run['metrics'].get('reused', 0)}")
    if "limits" in data:
        limits = data["limits"]
        lines += ["", "## Limited preview", "",
                  f"Up to {limits['files']} source files, {limits['directories']} directories, "
                  f"depth {limits['depth']}.",
                  "Limits reached · " + (", ".join(data["truncated"]) or "none")]

    coverage = data.get("coverage")
    if coverage:
        lines += ["", "## Inventory coverage", "",
                  "| Observed | Eligible | Inventoried | Failed | Skipped |",
                  "|---:|---:|---:|---:|---:|",
                  f"| {coverage['found']} | {coverage['eligible']} | {coverage['parsed']} "
                  f"| {coverage['failed']} | {sum(coverage['skipped'].values())} |", "",
                  f"- Skipped · {counts(coverage['skipped'])}"]
        for key, title in (("pruned", "Pruned entries"), ("issues", "Issues"), ("languages", "Languages")):
            if key in data:
                lines.append(f"- {title} · {counts(data[key])}")
        if "max_bytes" in data:
            lines.append(f"- Per-file limit · {data['max_bytes']} bytes")
    if "analysis" in data:
        lines += structural_summary(data)
    if "flows" in data:
        from flow_report import render
        lines += render(data, literal)
    if "stack" in data:
        lines += ["", "## Declared stack", ""]
        lines += [f"- {literal(item['name'])} — {literal(item['evidence'])}"
                  for item in data["stack"]] or ["No recognized framework declarations observed."]
    if data.get("limitations"):
        lines += ["", "## Limitations", ""] + ["- " + note for note in data["limitations"]]
    return "\n".join(lines) + "\n"


def save(response, root, output):
    manifest = response["data"]["manifest"]
    project = manifest["project"]
    project_dir = store.safe_store(root, output, project).parent
    reports = project_dir / "reports"
    reports.mkdir(mode=0o700, exist_ok=True)
    if link(reports.lstat()) or reports.resolve(strict=True) != reports:
        raise store.StoreError("UNSAFE_OUTPUT")
    folder = reports / manifest["snapshot"]
    # Never reuse a version directory, including a pre-existing link.
    folder.mkdir(mode=0o700)
    response["data"]["reports"] = {"markdown": "INDEX.md", "json": "report.json"}
    try:
        for name, text in (("INDEX.md", markdown(response)),
                           ("report.json", json.dumps(response, ensure_ascii=False, indent=2) + "\n")):
            if link(folder.lstat()) or folder.resolve(strict=True) != folder:
                raise store.StoreError("UNSAFE_OUTPUT")
            with (folder / name).open("xb") as handle:
                handle.write(text.encode("utf-8"))
    except (OSError, RuntimeError, store.StoreError):
        del response["data"]["reports"]
        raise
