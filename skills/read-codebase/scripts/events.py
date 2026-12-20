"""Rebind static event sites for each snapshot. Never imply runtime delivery."""
from collections import Counter, defaultdict

from resolver import resolve_reference
from snapshot_store import StoreError, require


def resolve(resolver):
    records = resolver.graph.events
    apps = {f["source"]: f["site"] for f in records if f["kind"] == "app"}
    workers = defaultdict(list)

    def bind(record):
        fact = dict(record, status="EXTRACTED")
        proof = set(fact["evidence"])
        ref = fact.pop("app_ref", None)
        if ref:
            source = fact["source"]
            scope = resolver.parents[source] if fact["kind"] == "consumer" else source
            app = resolve_reference(resolver, scope, ref, proof, assignments=apps)
            if app not in apps:
                return None  # A method named task/send_task alone is insufficient.
            fact.update(namespace=app, target=app)
            proof.add(apps[app])
        if fact.get("dynamic_queue"):
            fact.update(status="UNKNOWN", reason="dynamic_queue")
        elif "topic" in fact and not fact["topic"] and not fact.get("implicit_name"):
            fact.update(status="UNKNOWN", reason="dynamic_topic")
        elif fact["kind"] == "external" and not fact["host"]:
            fact.update(status="UNKNOWN", reason="dynamic_or_invalid_url")
        fact["evidence"] = sorted(proof)
        return fact

    for record in records:
        if record["kind"] == "consumer":
            worker = bind(record)
            if worker:
                if worker["provider"] == "celery":
                    workers[worker["source"]].append(worker)
                yield worker
    for record in records:
        if record["kind"] == "consumer":
            continue
        if record["kind"] == "retry" and record["source"] not in workers:
            continue
        if "task_ref" in record:
            proof = set(record["evidence"])
            task = resolve_reference(resolver, record["source"], record["task_ref"], proof)
            if task not in workers:
                # An explicitly imported task can disappear between snapshots.
                # Keep only a possible dispatch site, never a stale target.
                root = record["task_ref"].split(".")[0]
                scope = record["source"]
                while scope and (scope, root) not in resolver.graph.shadowed:
                    if resolver.locals.get((scope, root)):
                        break
                    imports = resolver.imported.get((scope, root))
                    if imports:
                        if len(imports) == 1 and "target" not in imports[0]:
                            proof.update(imports[0]["evidence"])
                            yield dict(record, status="UNKNOWN", reason="unresolved_task", evidence=sorted(proof))
                        break
                    scope = resolver.parents.get(scope)
                continue
            fact = dict(record, target=task, status="INFERRED")
            if len(workers[task]) == 1:
                worker, = workers[task]
                proof.update(worker["evidence"])
                fact.update(namespace=worker.get("namespace"), topic=worker["topic"])
                if fact["dynamic_queue"]:
                    fact.update(status="UNKNOWN", reason="dynamic_queue")
            else:
                fact.update(status="UNKNOWN", reason="ambiguous_consumer")
            yield dict(fact, evidence=sorted(proof))
        else:
            fact = bind(record)
            if fact:
                yield fact


def match(facts):
    by_task, by_name = defaultdict(list), defaultdict(list)
    for i, f in enumerate(facts):
        if f["kind"] == "consumer":
            by_task[f["source"]].append(i)
            if f.get("namespace") and f["topic"]:
                by_name[f["provider"], f["namespace"], f["topic"]].append(i)
    links, gaps = [], []
    for i, f in enumerate(facts):
        reason = f.get("reason")
        if f["kind"] == "publish" and not reason:
            direct = "task_ref" in f
            choices = by_task[f["target"]] if direct else by_name[f["provider"], f["namespace"], f["topic"]]
            if len(choices) != 1:
                reason = "ambiguous_consumer" if choices else "no_consumer"
            else:
                j, = choices
                worker = facts[j]
                if worker.get("reason"):
                    reason = worker["reason"]
                elif f["queue"] and worker["queue"] and f["queue"] != worker["queue"]:
                    reason = "queue_mismatch"
                else:
                    links.append(dict(publisher=i, consumer=j, status="INFERRED",
                                      reason="task_reference" if direct else "namespace_and_topic",
                                      evidence=sorted(set(f["evidence"] + worker["evidence"]))))
        if reason:
            gaps.append(dict(fact=i, reason=reason))
    return links, gaps


def project(data, graph, nodes, proofs):
    if data["profile"]["parser"].get("events") != "python-events-1":
        raise StoreError("EVENTS_UNAVAILABLE")
    require("events" in graph)
    facts = sorted(graph["events"], key=lambda f: (proofs[f["site"]]["path"],
                                                   proofs[f["site"]]["lines"], f["kind"]))
    links, gaps = match(facts)
    selected = sorted({f[k] for f in facts for k in ("source", "target") if k in f})
    rows = [nodes[k] for k in selected]
    evidence = {i for item in rows + facts for i in item["evidence"]}
    data["limitations"].extend([
        "Static Python broker imports, Celery tasks and direct requests/httpx calls only.",
        "A matching declaration does not establish routing, delivery, execution, retries or HTTP success.",
        "Dynamic bindings, custom clients and unrecognized tasks may be absent. HTTP hosts may be internal.",
    ])
    return dict(data, delivery=None, consumption=None, facts=facts, candidates=links, unresolved=gaps,
                nodes=rows, evidence=[proofs[i] for i in sorted(evidence)],
                counts=dict(sorted(Counter(f["kind"] for f in facts).items())))


def markdown_lines(data, literal):
    names = {n["id"]: n["name"] for n in data["nodes"]}
    proofs = {p["id"]: p for p in data["evidence"]}
    facts = data["facts"]
    reasons = {u["fact"]: u["reason"] for u in data["unresolved"]}
    lines = ["", f"Snapshot · {data['snapshot']} · Lane · {literal(data['lane'])}",
             f"Active · {data['active'] or 'none'} · Current lane · {literal(data['current_lane'])}",
             "", "**Delivery and consumption unknown.** No broker, worker or HTTP service was contacted.",
             "", "## Messaging and service calls", "", f"Showing {min(50, len(facts))} of {len(facts)} facts."]
    if facts:
        lines += ["", "| # | Symbol | Kind | Operation | Detail | Status | Saved location |",
                  "|---|---|---|---|---|---|---|"]
    for i, f in enumerate(facts[:50]):
        p = proofs[f["site"]]
        start, end = p["lines"]
        site = p["path"] + f" L{start}" + (f"–{end}" if start != end else "")
        details = [f"{k} {f[k]}" for k in ("topic", "queue", "max_retries", "countdown", "host")
                   if f.get(k) is not None]
        if f.get("retry_backoff"):
            details.append("backoff")
        if i in reasons:
            details.append(reasons[i])
        fields = (i, names[f["source"]], f["kind"], f["provider"] + "." + f["operation"],
                  " · ".join(details) or "—", f["status"], site)
        lines.append("| " + " | ".join(map(literal, fields)) + " |")
    pairs = data["candidates"]
    lines += ["", "## Candidate consumers", "", f"Showing {min(50, len(pairs))} of {len(pairs)} pairs.", ""]
    for link in pairs[:50]:
        i, j = link["publisher"], link["consumer"]
        lines.append(f"- INFERRED · #{i} {literal(names[facts[i]['source']])} → "
                     f"#{j} {literal(names[facts[j]['source']])} · {literal(link['reason'])}")
    lines += ["", "Use JSON for all facts, evidence and unresolved sites.", ""]
    return lines + ["- " + line for line in data["limitations"]]
