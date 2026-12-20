"""Render saved source references without echoing the search operand."""


def render(data, literal):
    manifest = data.get("manifest", data)
    proofs = {p["id"]: p for p in data.get("graph", data)["evidence"]}
    lines = ["", "## Static flows", "",
             f"Snapshot · {manifest['snapshot']} · Lane · {literal(manifest['lane'])} · "
             f"Depth · {literal(manifest['profile']['depth'])}",
             f"Graph SHA-256 · {manifest['graph_hash']}", "",
             "Steps follow a static path and source locations. They do not establish execution order, "
             "authorization or successful effects. Alternatives and consumers are separate."]
    if "current_lane" in data:
        lines.append(f"Active · {data['active'] or 'none'} · Current lane · {literal(data['current_lane'])}")
    if data.get("truncated"):
        lines += ["", "**Partial coverage.** A traversal or output limit was reached."]
    if data.get("reason"):
        lines += ["", "Selection · " + literal(data["reason"])]
        for entry in data["candidates"]:
            lines.append("- " + literal(entry["service"] + " " + entry["method"] + " " + entry["path"]))
    for flow in data["flows"]:
        lines += ["", "### " + literal(f'{flow["method"]} {flow["path"]} · {flow["service"]} · {flow["handler"]}'),
                  "", "INFERRED · Execution, delivery and consumption unknown."]
        for group, heading in (("steps", "Candidate path"), ("alternatives", "Decisions and failure paths"),
                               ("async_candidates", "Possible consumers")):
            lines += ["", "#### " + heading, ""]
            if not flow[group]:
                lines.append("No supported evidence.")
                continue
            lines += ["| # | Observation | Status | Saved source |", "|---|---|---|---|"]
            for step in flow[group]:
                p = proofs[step["site"]]
                a, b = p["lines"]
                where = p["path"] + f" L{a}" + (f"–{b}" if a != b else "") + " · " + p["hash"][:12]
                cells = (step["order"], step["label"], step["status"], where)
                lines.append("| " + " | ".join(map(literal, cells)) + " |")
        lines += ["", "Gaps · " + literal(", ".join(flow["gaps"]) or "none recorded")]
    return lines + ["", "Use JSON for full hashes and supporting evidence IDs."]
