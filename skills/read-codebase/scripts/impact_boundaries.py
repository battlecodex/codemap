"""Keep registration, HTTP and possible asynchronous delivery separate from local calls."""
from collections import defaultdict

from layers import evidence


def collect(view, reached, output, selected, refs, limits, gaps, max_rows):
    layers = view["layers"]
    backend, ui, events = (layers[k]["facts"] for k in ("backend", "frontend", "events"))
    if layers["backend"]["truncated"]:
        limits.add("backend")
    contracts = {}
    affected_routes = set()
    client_side = defaultdict(list)
    for match in view["clients"]:
        request = ui[match["request"]]
        if match["contract"] is not None and request["source"] in reached:
            client_side[match["contract"]].append(request)

    def append(group, row, ids):
        if len(output[group]) >= max_rows:
            limits.add(group)
            return False
        output[group].append(row)
        selected.update(ids)
        refs.update(row["evidence"])
        return True

    for i, ep in enumerate(layers["backend"]["endpoints"]):
        registration = [backend[j] for j in ep["via"]]
        hooks = [backend[j] for k in ("middleware", "dependencies", "error_handlers") for j in ep[k]]
        triggers = [f for f in hooks if f.get("target") in reached]
        if ep["handler"] in reached:
            basis = "handler"
        elif ep["app"] in reached or any(f.get("owner") in reached for f in registration):
            basis = "registration"
        elif triggers:
            basis = "framework_hook"
        elif i in client_side:
            # Review compatibility only. Do not put the server on the local call path.
            basis = "client_binding"
            triggers = client_side[i][:1]
        else:
            continue
        row = {key: ep[key] for key in ("service", "method", "path", "handler", "duplicate")}
        checks = [backend[j] for j in ep["checks"]]
        row.update(status="INFERRED", basis=basis, evidence=evidence(registration + triggers + checks),
                   error_codes=sorted({f["code"] for f in checks if f["kind"] == "error" and f.get("code")}),
                   site=registration[-1]["site"])
        if append("contracts", row, [ep["handler"]]):
            contracts[i] = row
            affected_routes.add((ep["method"], ep["path"]))
            if ep["duplicate"]:
                gaps.add("duplicate_registration")

    # Prefer the saved route witness. A component with no route may still call a wrapper.
    callers = defaultdict(list)
    for fact in ui:
        if fact["kind"] == "calls":
            callers[fact["target"]].append(fact)
    for match in view["clients"]:
        request = ui[match["request"]]
        key = match["contract"]
        if key is None:
            if ((request["method"], request["path"]) in affected_routes or request["source"] in reached):
                gaps.add(match["reason"])
            continue
        if key not in contracts:
            continue
        chain = [ui[j] for j in request.get("via") or ()]
        ids = [f["target"] for f in chain]
        if not chain:
            links = callers[request["source"]]
            if len(links) > max_rows:
                limits.add("client_callers")
            chain = links[:max_rows]
            ids = [f["source"] for f in chain]
        endpoint = contracts[key]
        if endpoint["basis"] == "client_binding" and request["source"] not in reached:
            continue
        proof = sorted(set(evidence(chain + [request]) + endpoint["evidence"]))
        row = dict(source=request["source"], handler=endpoint["handler"], service=endpoint["service"],
                   method=request["method"], path=request["path"], ui=ids, evidence=proof,
                   status="INFERRED", basis=match["reason"], unknown=request["unknown"], routing_verified=None)
        append("http_candidates", row, [*ids, request["source"]])
        gaps.add("http_routing_unverified")

    for match in layers["events"]["candidates"]:
        pub, worker = (events[match[k]] for k in ("publisher", "consumer"))
        if pub["source"] not in reached and worker["source"] not in reached:
            continue
        row = dict(publisher=pub["source"], consumer=worker["source"], topic=pub["topic"],
                   queue=pub["queue"] or worker["queue"], status="INFERRED", basis=match["reason"],
                   evidence=match["evidence"], delivery=None, consumption=None, site=pub["site"])
        append("async_candidates", row, [pub["source"], worker["source"]])
        gaps.add("delivery_unverified")
    for item in layers["events"]["unresolved"]:
        i = item["fact"]
        if events[i]["source"] in reached:
            gaps.add(item["reason"])
