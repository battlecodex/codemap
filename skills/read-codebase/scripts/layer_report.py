"""Bounded Markdown presentation. Source-controlled values go through literal()."""
from collections import defaultdict

import frontend


def render(data, literal):
    nodes = {n["id"]: n for n in data["nodes"]}
    proofs = {p["id"]: p for p in data["evidence"]}
    layers = data["layers"]
    ui, be, db, ev = (layers[k]["facts"] for k in ("frontend", "backend", "database", "events"))
    endpoints = layers["backend"]["endpoints"]

    def name(key):
        return nodes[key]["name"]

    def at(f):
        p = proofs[f["site"]] if "site" in f else frontend.site(f, nodes, proofs)
        a, b = p["lines"]
        return p["path"] + f" L{a}" + (f"–{b}" if b != a else "")

    def table(*cells):
        lines.append("| " + " | ".join(map(literal, cells)) + " |")

    def preview(items):
        items = list(dict.fromkeys(items))
        return ", ".join(items[:6]) + (" …" if len(items) > 6 else "") if items else "—"

    lines = ["", f"Snapshot · {data['snapshot']} · Lane · {literal(data['lane'])}",
             f"Active · {data['active'] or 'none'} · Current lane · {literal(data['current_lane'])}",
             f"Graph SHA-256 · {data['graph_hash']}", "",
             "**Static candidates only.** No application or service was run."]
    if data["truncated"]:
        lines += ["", "**Incomplete.** A traversal, site or diagram limit was reached."]
    lines += ["", "## API contracts", "",
              f"Registrations · {len(endpoints)}. Request and response schemas unknown. Duplicate routes are retained.",
              "", "| ID | Method and path | Service and handler | Dependencies | Check or error | Data sites | Route |",
              "|---|---|---|---|---|---|---|"]
    for i, row in enumerate(data["contracts"][:50]):
        ep = endpoints[i]
        deps = preview(be[j].get("name") or "?" for j in ep["dependencies"])
        checks = []
        for j in ep["checks"]:
            f = be[j]
            if f["kind"] == "role":
                checks.append("role " + f["operator"] + " " + (f["role"] or "?"))
            if f["kind"] == "error":
                checks.append("HTTP " + str(f.get("code") or "?"))
        tables = preview(db[j]["kind"] + " " + (db[j].get("table") or "?")
                         for j in row["data"] if db[j]["kind"] in ("read", "write"))
        table(f"A{i}" + (" duplicate" if row["duplicate"] else ""), row["method"] + " " + row["path"],
              row["service"] + " → " + name(row["handler"]), deps, preview(checks), tables, at(be[ep["via"][-1]]))
    lines += ["", "## Frontend → API", "",
              "| UI path | Request | Candidate | Unverified | Client site |", "|---|---|---|---|---|"]
    for binding in data["clients"][:50]:
        f = ui[binding["request"]]
        steps = [ui[j] for j in f["via"] or []]
        path = []
        for step in steps:
            if step.get("path"):
                path.append(step["path"])
            if step.get("event"):
                path.append(step["event"])
            path.append(name(step["target"]))
        if not steps:
            path.append(name(f["source"]))
        match = binding["contract"]
        table(" → ".join(path), (f["method"] or "?") + " " + (f["path"] or "?"),
              f"A{match} INFERRED" if match is not None else binding["reason"], preview(f["unknown"]), at(f))

    lines += ["", "## Backend and permission branches", ""]
    for i, row in enumerate(data["contracts"][:50]):
        ep = endpoints[i]
        chain = [name(ep["handler"])] + [name(ep["calls"][j]["target"]) for j in row["calls"]]
        lines.append(f"- A{i} · " + literal("Reachable from handler · " + preview(chain)))
        for item in row["permissions"][:10]:
            role, error = be[item["role"]], be[item["error"]]
            lines.append("  - " + literal(f'{name(role["source"])} · role {role["operator"]} '
                                          f'{role.get("role") or "?"} · {item["branch"]} → HTTP '
                                          f'{error.get("code") or "?"} · {at(role)} · {at(error)}'))
    if not endpoints:
        lines.append("No supported registration found.")

    owners = defaultdict(list)
    for i, row in enumerate(data["contracts"]):
        for key in ("data", "events"):
            for j in row[key]:
                owners[key, j].append(f"A{i}")

    lines += ["", "## Database", "", "Declared schema and access candidates. Live schema unknown.", "",
              "| API | Symbol | Kind | Detail | Status | Site |", "|---|---|---|---|---|---|"]
    for i, f in enumerate(db[:50]):
        detail = [str(f[k]) for k in ("direction", "operation", "table", "column", "reference", "target_table",
                                       "reason") if f.get(k)]
        if f.get("primary_key"):
            detail.append("PK")
        table(preview(owners["data", i]), name(f["source"]), f["kind"], " · ".join(detail) or "—",
              f["status"], at(f))
    lines += ["", "## Events and services", "", "**Delivery and consumption unknown.**", "",
              "| API | Symbol | Kind | Detail | Candidate or gap | Site |", "|---|---|---|---|---|---|"]
    gaps = {x["fact"]: x["reason"] for x in layers["events"]["unresolved"]}
    for link in layers["events"]["candidates"]:
        worker = ev[link["consumer"]]
        gaps[link["publisher"]] = "INFERRED → " + name(worker["source"]) + " · " + at(worker)
    for i, f in enumerate(ev[:50]):
        detail = [f["operation"]] + [f"{k} {f[k]}" for k in ("topic", "queue", "host", "max_retries", "countdown")
                                     if f.get(k) is not None]
        table(preview(owners["events", i]), name(f["source"]), f["kind"], " · ".join(detail),
              gaps.get(i, "—"), at(f))

    for key, heading in (("erd", "ERD · declared foreign keys"), ("sequence", "Sequence · one candidate path")):
        diagram = data["diagrams"][key]
        lines += ["", "## " + heading, ""]
        if diagram["mermaid"]:
            if key == "sequence":
                lines.append(f'Client at {literal(at(ui[diagram["request"]]))} · A{diagram["contract"]} · '
                             f'Data at {literal(at(db[diagram["access"]]))}')
            else:
                lines.append("Arrows point from the referencing field to the referenced field. Cardinality unknown.")
            lines += ["", "```mermaid", diagram["mermaid"], "```"]
        else:
            lines.append("Diagram omitted · " + literal(diagram["reason"]))
    lines += ["", "## Coverage and limits", ""]
    for key, layer in layers.items():
        gaps = (sum(item["contract"] is None for item in data["clients"]) if key == "frontend"
                else len(layer["unresolved"]))
        label = "unmatched requests" if key == "frontend" else "reported gaps"
        lines.append(f'- {key} · {len(layer["facts"])} facts · {gaps} {label}')
    lines += ["- " + text for text in data["limitations"]]
    return lines + ["- Preview up to 50 rows per table and 10 branches per registration. "
                    "Use JSON for full details, unresolved sites and saved hashes."]
