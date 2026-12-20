"""Resolve static Python data facts. No database or cache client is loaded."""
from collections import Counter, defaultdict

from resolver import resolve_reference
from snapshot_store import StoreError, require


def resolve(resolver):
    records = resolver.graph.database
    models = {}
    tables = defaultdict(list)
    columns = defaultdict(list)
    attributes = defaultdict(list)
    for f in records:
        if f["kind"] == "model" and f["table"]:
            models[f["source"]] = f
            tables[f["table"]].append(f["source"])
        if f["kind"] == "column" and f.get("column"):
            columns[f["source"], f["column"]].append(f["site"])
            attributes[f["source"], f["attribute"]].append(f)

    for f in records:
        kind = f["kind"]
        proof = set(f["evidence"])
        reason = f.get("reason")
        result = dict(f, status="EXTRACTED")
        target = None
        if kind == "foreign_key":
            table, _, column = (f["reference"] or "").rpartition(".")
            matches = tables[table]
            if len(matches) != 1:
                reason = "ambiguous_table" if matches else "unknown_table"
            elif len(columns[matches[0], column]) != 1:
                reason = "unknown_or_ambiguous_column"
            else:
                target = matches[0]
                proof.update(columns[target, column])
        elif "model" in f:
            candidate = resolve_reference(resolver, f["source"], f["model"], proof)
            if not candidate and kind == "read" and f["model"] and "." in f["model"]:
                model, attr = f["model"].rsplit(".", 1)
                parent = resolve_reference(resolver, f["source"], model, proof)
                matches = attributes[parent, attr]
                if len(matches) == 1:
                    candidate = parent
                    proof.add(matches[0]["site"])
                    result["column"] = matches[0]["column"]
            if candidate in models:
                target = candidate
            else:
                reason = "unresolved_model"
        elif kind in ("read", "write", "transaction", "cache"):
            result["status"] = "INFERRED"
        if "table" in f and not f["table"]:
            reason = "dynamic_table"
        if kind == "column" and not f["column"]:
            reason = "dynamic_column"
        if kind == "migration" and (None in f["columns"] + f["references"] or
                                    ("new_table" in f and not f["new_table"])):
            reason = "dynamic_migration"
        if reason:
            result.update(status="UNKNOWN", reason=reason)
        elif target:
            model = models[target]
            proof.add(model["site"])
            proof.update(resolver.nodes[target]["evidence"])
            result.update(target=target, status="INFERRED")
            result["table" if kind in ("read", "write") else "target_table"] = model["table"]
        result["evidence"] = sorted(proof)
        yield result


def project(data, graph, nodes, proofs):
    if data["profile"]["parser"].get("database") != "python-data-1":
        raise StoreError("DATABASE_UNAVAILABLE")
    require("database" in graph)
    facts = sorted(graph["database"], key=lambda f: (proofs[f["site"]]["path"],
                                                    proofs[f["site"]]["lines"], f["kind"]))
    selected = sorted({f[key] for f in facts for key in ("source", "target") if key in f})
    rows = [nodes[key] for key in selected]
    evidence = {i for item in rows + facts for i in item["evidence"]}
    unknown = [dict(fact=i, reason=f["reason"]) for i, f in enumerate(facts) if f["status"] == "UNKNOWN"]
    data["limitations"].extend([
        "Declarations and migration operations do not establish the live schema or applied revisions.",
        "Session and cache operations are static candidates. Execution, commit success and cached contents are unknown.",
        "Coverage is limited to supported Python SQLAlchemy, Alembic, Redis and functools patterns.",
        "Dynamic statements, other drivers, custom wrappers and implicit writes may be missing.",
    ])
    return dict(data, live_schema=None, facts=facts, nodes=rows, evidence=[proofs[i] for i in sorted(evidence)],
                unresolved=unknown, counts=dict(sorted(Counter(f["kind"] for f in facts).items())))


def markdown_lines(data, literal):
    nodes = {n["id"]: n["name"] for n in data["nodes"]}
    proofs = {p["id"]: p for p in data["evidence"]}
    lines = ["", f"Snapshot · {data['snapshot']} · Lane · {literal(data['lane'])}",
             f"Active · {data['active'] or 'none'} · Current lane · {literal(data['current_lane'])}",
             "", "**Live database state unknown.** No database or cache was queried."]
    sections = [
        ("Declared models and relations", {"model", "column", "relationship", "foreign_key"}),
        ("Migration source", {"migration"}),
        ("Access, transactions and cache", {"read", "write", "statement", "transaction", "cache"}),
    ]
    for heading, kinds in sections:
        rows = [f for f in data["facts"] if f["kind"] in kinds]
        lines.extend(["", "## " + heading, "", f"Showing {min(len(rows), 50)} of {len(rows)} facts."])
        if not rows:
            continue
        lines += ["", "| Symbol | Kind | Table | Detail | Status | Saved location |", "|---|---|---|---|---|---|"]
        for f in rows[:50]:
            p = proofs[f["site"]]
            start, end = p["lines"]
            detail = [str(f[key]) for key in ("direction", "client", "operation", "column", "attribute", "reference")
                      if f.get(key) and not (key == "attribute" and f[key] == f.get("column"))]
            if f.get("primary_key"):
                detail.append("primary key")
            if "target" in f:
                detail.append("→ " + nodes[f["target"]])
            for key in ("columns", "references"):
                if f.get(key):
                    detail.append(key + " " + ", ".join(v or "?" for v in f[key][:12]))
                    if len(f[key]) > 12:
                        detail.append("…")
            if f.get("new_table"):
                detail.append("→ " + f["new_table"])
            if f.get("reason"):
                detail.append(f["reason"])
            site = p["path"] + f" L{start}" + (f"–{end}" if start != end else "")
            fields = (nodes[f["source"]], f["kind"], f.get("table") or "—", " · ".join(detail) or "—",
                      f["status"], site)
            lines.append("| " + " | ".join(map(literal, fields)) + " |")
    lines += ["", "Use JSON for the complete evidence, locations and hashes.", ""]
    return lines + ["- " + line for line in data["limitations"]]
