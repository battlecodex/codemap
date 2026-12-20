"""Bounded presentation of one static impact query, with a separate proposed test plan."""


def render(data, literal):
    nodes = {item["id"]: item for item in data["nodes"]}
    proofs = {item["id"]: item for item in data["evidence"]}

    def name(key):
        n = nodes[key]
        return n["module"] if n["kind"] == "module" else n["module"] + "::" + n["name"]

    def location(key):
        p = proofs[key]
        a, b = p["lines"]
        return p["path"] + f" L{a}" + (f"–{b}" if a != b else "") + " · " + p["hash"][:12]

    def site(row):
        if "site" in row:
            return location(row["site"])
        ids = [key for key in row["evidence"] if proofs[key]["path"] == nodes[row["source"]]["module"]]
        if not ids:
            ids = row["evidence"]
        return location(min(ids, key=lambda k: (proofs[k].get("role") not in ("call", "frontend", "database",
                                                                             "backend"), proofs[k]["lines"])))

    def table(*fields):
        out.append("| " + " | ".join(map(literal, fields)) + " |")

    def section(title, rows):
        out.extend(["", "## " + title, ""])
        if not rows:
            out.append("No supported links found.")
        elif len(rows) > 20:
            out.append(f"Showing 20 of {len(rows)}.")
        return rows[:20]

    focus = nodes[data["focus"]]
    out = ["", f"Snapshot · {data['snapshot']} · Lane · {literal(data['lane'])}",
           f"Active · {data['active'] or 'none'} · Current lane · {literal(data['current_lane'])}",
           f"Graph SHA-256 · {data['graph_hash']}", "",
           "**PLANNED** · Assess a possible change to " + literal(name(data["focus"])),
           "Target · " + literal(location(focus["evidence"][0])),
           "No change applied. No tests executed by this query."]
    if data["truncated"]:
        out += ["", "**Incomplete** · " + literal(", ".join(data["limits"]["reached"]))]
    for key, title in (("direct_callers", "Direct callers"), ("transitive", "Transitive callers"),
                       ("related", "Other static bindings"), ("references", "Imports and re-exports")):
        rows = section(title, data[key])
        if rows:
            out += ["", "| Distance | Consumer → dependency | Relations | Saved source |", "|---|---|---|---|"]
        for row in rows:
            table(row["distance"], " → ".join(map(name, row["path"])), " → ".join(row["kinds"]), site(row))

    for row in section("API contracts to review", data["contracts"]):
        text = f'{row["method"]} {row["path"]} · {row["service"]} · {row["basis"]}'
        if row["duplicate"]:
            text += " · duplicate registration"
        if row["error_codes"]:
            text += " · error branches " + ", ".join(map(str, row["error_codes"]))
        out.append("- " + literal(text + " · " + site(row)))
    for row in section("Possible HTTP clients", data["http_candidates"]):
        text = f'{row["method"]} {row["path"]} · {name(row["source"])} · routing unverified'
        out.append("- " + literal(text + " · " + site(row)))
        if row["ui"]:
            out.append("  - UI evidence · " + literal(", ".join(dict.fromkeys(map(name, row["ui"])))))
    for row in section("Possible asynchronous consumers", data["async_candidates"]):
        text = f'{name(row["publisher"])} → {row["topic"] or "?"} → {name(row["consumer"])}'
        out.append("- " + literal(text + " · delivery unknown · " + site(row)))
    for row in section("Candidate test files", data["test_candidates"]):
        out.append("- " + literal(row["module"] + " · " + row["basis"] + " · " + site(row)))

    out += ["", "## Proposed checks · PLANNED", ""]
    for check in data["plan"]["checks"][:30]:
        action = check["action"]
        if action == "review_target":
            text = "Review the target declaration and its direct callers before changing it."
        elif action in ("run_test", "review_test"):
            text = ("Run " if action == "run_test" else "Inspect import-only candidate ") + check["module"]
        else:
            row = data[check["group"]][check["index"]]
            if action == "check_api":
                text = f'Check {row["method"]} {row["path"]} on {row["service"]} for success and known errors.'
            elif action == "verify_client_and_routing":
                text = "Verify routing, response shape and failure handling in " + name(row["source"])
            else:
                text = "Check the message contract independently at " + name(row["publisher"]) + " and " + name(row["consumer"])
        out.append("- " + literal(text))
    out += ["", "## Assumptions and gaps", ""]
    out.extend("- " + line for line in data["assumptions"] + data["limitations"])
    if data["gaps"]:
        out.append("- " + literal(", ".join(data["gaps"])))
    return out + ["", "Static candidates only. See JSON for bounded paths, full evidence and all proposed checks."]
