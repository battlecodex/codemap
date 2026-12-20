"""Join four projections of one verified graph. No source reads or runtime claims."""
from collections import defaultdict, deque
import re

import backend
import database
import events
import frontend

MAX_SITES = 100
MAX_FKS = 40


def evidence(records):
    return sorted({key for record in records for key in record["evidence"]})


def contracts(layers):
    """Follow only direct handler call paths. Dependency and middleware calls stay separate."""
    sites = defaultdict(list)
    for group, kinds in (("database", {"read", "write", "cache", "transaction"}),
                         ("events", {"publish", "external"})):
        for i, f in enumerate(layers[group]["facts"]):
            if f["kind"] in kinds:
                sites[f["source"]].append(("data" if group == "database" else group, i))

    facts = layers["backend"]["facts"]
    for i, ep in enumerate(layers["backend"]["endpoints"]):
        row = {k: ep[k] for k in ("service", "method", "path", "handler", "duplicate")}
        row.update(endpoint=i, status="INFERRED", data=[], events=[], calls=[], permissions=[],
                   truncated=False, request_schema=None, response_schema=None)
        checks = ep["checks"]
        roles = {facts[j]["site"]: j for j in checks if facts[j]["kind"] == "role"}
        for j in checks:
            f = facts[j]
            if f["kind"] == "error" and f.get("condition") in roles:
                row["permissions"].append(dict(role=roles[f["condition"]], error=j, branch=f["branch"]))
        outgoing = defaultdict(list)
        for j, edge in enumerate(ep["calls"]):
            outgoing[edge["source"]].append((j, edge["target"]))
        pending = deque([ep["handler"]])
        seen = {ep["handler"]}
        while pending:
            key = pending.popleft()
            for field, index in sites[key]:
                if len(row["data"]) + len(row["events"]) >= MAX_SITES:
                    row["truncated"] = True
                    break
                row[field].append(index)
            if row["truncated"]:
                break
            for j, target in outgoing[key]:
                if target not in seen:
                    seen.add(target)
                    row["calls"].append(j)
                    pending.append(target)
        yield row


def clients(layers, rows, nodes):
    exact = defaultdict(list)
    templates = defaultdict(list)
    for i, row in enumerate(rows):
        if "{" in row["path"]:
            templates[row["method"]].append(row["path"].partition("{")[0])
        else:
            exact[row["method"], row["path"]].append(i)
    for i, f in enumerate(layers["frontend"]["facts"]):
        if f["kind"] != "request":
            continue
        path, method = f["path"], f["method"]
        options = exact.get((method, path), ())
        item = dict(request=i, status="UNKNOWN", contract=None)
        if not path or not method or "{" in path:
            reason = "dynamic_request"
        elif not f["linked_to_ui"]:
            reason = "detached_client"
        elif layers["backend"]["truncated"]:
            reason = "incomplete_backend"
        elif not options:
            reason = "no_endpoint"
        elif len(options) != 1 or any(path.startswith(prefix) for prefix in templates[method]):
            reason = "ambiguous_endpoint"
        else:
            row = rows[options[0]]
            sources = [f["source"], row["handler"]]
            sources.extend(layers["frontend"]["facts"][j]["source"] for j in f["via"] or [])
            if any(re.search(r"(^|[/_.-])(?:__mocks__|mocks?|tests?|fixtures?|stubs?)(?=$|[/_.-])",
                             nodes[k]["module"], re.I) for k in sources):
                reason = "possible_mock"
            else:
                item.update(status="INFERRED", contract=options[0])
                reason = "method_and_path_only"
        yield dict(item, reason=reason)


def safe(value):
    """Restrict labels to plain tokens. Full source names remain in escaped tables."""
    return re.sub(r"[^a-zA-Z0-9._ /-]", "_", str(value))[:64] or "unknown"


def erd(facts):
    # Mermaid FK arrows avoid inventing optionality or cardinality.
    columns = defaultdict(list)
    for f in facts:
        if f["kind"] == "column" and f["status"] != "UNKNOWN":
            columns[f["source"], f["column"]].append(f)
    ids, relations, proof, lines = {}, [], [], ["flowchart LR"]
    truncated = False
    for i, f in enumerate(facts):
        if f["kind"] != "foreign_key" or "target" not in f or f["status"] == "UNKNOWN":
            continue
        field = f["reference"].rsplit(".", 1)[-1]
        left, right = columns[f["source"], f["column"]], columns[f["target"], field]
        if len(left) != 1 or len(right) != 1:
            continue
        if len(relations) == MAX_FKS:
            truncated = True
            break
        for key in ("source", "target"):
            model = f[key]
            if model not in ids:
                ids[model] = "T" + str(len(ids) + 1)
                name = f["table" if key == "source" else "target_table"]
                lines.append(f'    {ids[model]}["{safe(name)}"]')
        label = f'FK {safe(f["column"])} to {safe(field)}'
        lines.append(f'    {ids[f["source"]]} -->|"{label}"| {ids[f["target"]]}')
        relations.append(i)
        proof.extend([f, *left, *right])
    return dict(mermaid="\n".join(lines) if relations else None, relations=relations,
                evidence=evidence(proof), truncated=truncated, reason=None if relations else "no_resolved_fk")


def sequence(layers, rows, bindings, nodes):
    """One bounded witness. Do not serialize sibling operations into an invented timeline."""
    ui, be, db = (layers[k]["facts"] for k in ("frontend", "backend", "database"))
    for binding in bindings:
        if binding["contract"] is None:
            continue
        row = rows[binding["contract"]]
        request = ui[binding["request"]]
        steps = [ui[j] for j in request["via"] or []]
        event = next((f for f in steps if f["kind"] == "event"), None)
        if not event or row["truncated"]:
            continue
        access = next((j for j in row["data"] if db[j]["kind"] in ("read", "write") and
                       db[j].get("target") and db[j].get("table") and db[j]["status"] != "UNKNOWN"), None)
        if access is None:
            continue
        ep = layers["backend"]["endpoints"][row["endpoint"]]
        parents = {ep["calls"][j]["target"]: ep["calls"][j] for j in row["calls"]}
        path, current = [], db[access]["source"]
        while current in parents:
            path.append(parents[current])
            current = parents[current]["source"]
        if current != ep["handler"]:
            continue
        proof = [*steps, request, db[access], *path]
        proof.extend(be[j] for group in ("via", "dependencies", "checks") for j in ep[group])
        handler = safe(nodes[ep["handler"]]["name"])
        lines = ["sequenceDiagram", "    participant UI as Interface", "    participant C as HTTP client",
                 f"    participant A as API {handler}", "    participant D as Data access",
                 "    Note over UI,D: Static candidate only",
                 f'    UI->>C: {safe(event["event"])}',
                 f'    C-->>A: {safe(row["method"])} {safe(row["path"])} candidate']
        for branch in row["permissions"][:3]:
            role, error = be[branch["role"]], be[branch["error"]]
            if error.get("code") and role.get("role"):
                operator = {"!=": "differs from", "==": "equals", "in": "in", "not in": "not in"}
                condition = operator[role["operator"]] + " " + safe(role["role"])
                side = "true" if branch["branch"] == "then" else "false"
                lines.append(f'    Note over A: Role {condition} - {side} branch raises HTTP {safe(error["code"])}')
        op = db[access]
        lines.append(f'    A->>D: {safe(nodes[op["source"]]["name"])} may {op["kind"]} {safe(op["table"])}')
        return dict(mermaid="\n".join(lines), request=binding["request"], contract=row["endpoint"],
                    access=access, evidence=evidence(proof), status="INFERRED", reason=None)
    return dict(mermaid=None, reason="no_complete_ui_to_model_path", evidence=[], status="UNKNOWN")


def project(data, graph, nodes, proofs):
    layers = {}
    ids, refs = set(), set()
    for mod in (frontend, backend, database, events):
        layer = mod.project(dict(profile=data["profile"], limitations=[]), graph, nodes, proofs)
        layer.pop("profile")
        ids.update(n["id"] for n in layer.pop("nodes"))
        refs.update(p["id"] for p in layer.pop("evidence"))
        layers[mod.__name__] = layer
    rows = list(contracts(layers))
    bindings = list(clients(layers, rows, nodes))
    tables = erd(layers["database"]["facts"])
    diagrams = dict(erd=tables, sequence=sequence(layers, rows, bindings, nodes))
    data["limitations"].extend([
        "Method and path alone cannot verify origin, rewrites or routing. Request and response schemas are unknown.",
        "Static checks do not prove authorization, call order, database state, delivery or consumption.",
        "Only recognized patterns are included. Diagram labels are shortened. See saved sites for full names.",
    ])
    return dict(data, layers=layers, contracts=rows, clients=bindings, diagrams=diagrams,
                nodes=[nodes[i] for i in sorted(ids)], evidence=[proofs[i] for i in sorted(refs)],
                truncated=layers["backend"]["truncated"] or tables["truncated"] or any(r["truncated"] for r in rows))


def markdown_lines(data, literal):
    from layer_report import render
    return render(data, literal)
