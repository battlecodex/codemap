"""Present evidence as static observations, keeping uncertainty and scope visible."""


def render(action, data, literal):
    def location(p):
        start, end = p["lines"]
        span = str(start) if start == end else f"{start}–{end}"
        return f"{literal(p['path'])} L{span} · {p['hash'][:12]}"

    lines = ["", f"Snapshot · {data['snapshot']} · Lane · {literal(data['lane'])}",
             f"Active · {data['active'] or 'none'} · Current lane · {literal(data['current_lane'])}",
             f"Graph SHA-256 · {data['graph_hash']}",
             f"Files inventoried · {data['coverage']['parsed']}"]
    if action == "ask":
        ctx = data["context"]
        nodes = {n["id"]: n for n in ctx["nodes"]}
        proofs = {p["id"]: p for p in ctx["evidence"]}
        budget = data["budget"]
        lines += ["", f"## Static evidence · {data['status']}", "",
                  f"Context · {budget['used_bytes']} / {budget['max_bytes']} bytes · Matches · {data['matches']}"]
        if data["reason"]:
            lines += ["", "Answer withheld · " + literal(data["reason"])]
        for fact in ctx["facts"]:
            lines.append(f"- {literal(fact['group'])} · {literal(fact['label'])} · "
                         f"{fact['status']} · {location(proofs[fact['site']])}")
        for edge in ctx["edges"]:
            p = next((proofs[i] for i in edge["evidence"] if proofs[i].get("role") == "call"),
                     proofs[edge["evidence"][0]])
            lines.append(f"- {literal(nodes[edge['source']]['name'])} → {literal(nodes[edge['target']]['name'])}"
                         f" · {literal(edge['kind'])} · {literal(edge['status'])} · {location(p)}")
        if nodes:
            lines += ["", "### Selected declarations", ""]
        for n in nodes.values():
            lines.append(f"- {literal(n['name'])} · {location(proofs[n['evidence'][0]])}")
    else:
        lines += ["", "## Integrity and freshness", "",
                  f"- Index · {data['integrity']} · Profile · {data['depth']}",
                  f"- Working tree · {data['freshness']}",
                  f"- Saved evidence · {data['evidence_count']}"]
        if data["changes"] is not None:
            counts = data["changes"]
            lines += [f"- Stale evidence · {data['stale_evidence']} · Scope changed · {data['scope_changed']}",
                      f"- Files · {counts['added']} added · {counts['changed']} changed · "
                      f"{counts['unavailable']} absent or excluded"]
        if data["unavailable_sources"]:
            lines += ["", "### Historical content unavailable in working tree", ""]
        for row in data["unavailable_sources"]:
            lines.append(f"- {literal(row['path'])} · {literal(row['reason'])} · {row['saved_hash'][:12]}")
        if data["conflicts"]:
            lines += ["", "### Possible conflicts", ""]
        for row in data["conflicts"]:
            route = literal(row["method"] + " " + row["path"])
            if row["kind"] == "documented_method":
                lines.append(f"- {route} · {literal(row['document'])} L{row['line']} · {row['hash'][:12]}"
                             f" · Registered methods · {literal(', '.join(row['registered']))}")
                lines.extend("  - Registration · " + location(p) for p in row["sites"])
            else:
                lines.append(f"- Duplicate {route} · {literal(row['service'])} · {location(row['site'])}")
    lines += ["", "## Limits", "", "Gaps · " + (", ".join(map(literal, data["gaps"])) or "none reported")]
    if data["truncated"]:
        lines.append("Results truncated. The listed records are incomplete.")
    lines.extend(data["limitations"])
    return lines
