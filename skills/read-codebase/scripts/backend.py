"""Bind FastAPI syntax to local symbols and project a saved service view."""
from collections import Counter, defaultdict, deque

from snapshot_store import StoreError, digest, require

MAX_DEPTH = 32
MAX_VISITS = 4096
MAX_ENDPOINTS = 1000


def resolve(resolver):
    """Use the same imports as the structural resolver, including re-exports."""
    records = resolver.graph.backend
    nodes = resolver.nodes
    owners = set()

    def lookup(module, expression, proof):
        if not expression:
            return None
        parts = expression.split(".")
        for index, name in enumerate(parts):
            local = resolver.locals.get((module, name), [])
            imports = resolver.imported.get((module, name), [])
            if len(local) + len(imports) != 1:
                return None
            if imports:
                target = imports[0].get("target")
                if not target:
                    return None
                proof.update(resolver.links[module, "imports", target])
            else:
                target = local[0]
            proof.update(nodes[target]["evidence"])
            if index + 1 < len(parts):
                if nodes[target]["kind"] != "module":
                    return None
                module = target
        return target

    for f in records:
        if f["kind"] not in ("app", "router"):
            continue
        module = resolver.modules[nodes[f["source"]]["module"]]
        base = f["factory"].split(".")[0]
        imports = resolver.imported.get((module, base), [])
        # A local class, a substituted package or a rebound name is insufficient.
        if (len(imports) != 1 or "target" in imports[0] or resolver.locals.get((module, base))
                or resolver.locals[module, f["name"]] != [f["source"]]
                or resolver.imported.get((module, f["name"]))):
            yield dict(f, status="UNKNOWN", reason="ambiguous_factory")
            continue
        owners.add(f["source"])
        yield dict(f, status="EXTRACTED", evidence=sorted(set(f["evidence"] + imports[0]["evidence"])))

    for f in records:
        kind = f["kind"]
        if kind in ("app", "router"):
            continue
        result = dict(f, status="EXTRACTED")
        proof = set(f["evidence"])
        module = resolver.modules[nodes[f["source"]]["module"]]
        if kind in ("include", "route", "middleware", "error_handler"):
            owner = lookup(module, f["receiver"], proof)
            if owner not in owners:
                yield dict(f, status="UNKNOWN", reason="unresolved_owner")
                continue
            result["owner"] = owner
        if kind in ("include", "route", "middleware", "error_handler", "dependency"):
            target = lookup(module, f["name"], proof)
            if kind == "include":
                valid = target in owners
                reason = "unresolved_router"
            else:
                valid = target and nodes[target]["kind"] in ("function", "class")
                reason = "unresolved_" + ("handler" if kind == "route" else kind)
            if valid:
                result.update(target=target, status="INFERRED")
            else:
                result.update(status="UNKNOWN", reason=reason)
        result["evidence"] = sorted(proof)
        yield result


class Projection:
    def __init__(self, graph, nodes):
        self.nodes = nodes
        self.facts = list(graph.get("backend", []))
        self.apps = []
        self.routers = {}
        self.children = defaultdict(list)
        self.middleware = defaultdict(list)
        self.handlers = defaultdict(list)
        self.dependencies = defaultdict(list)
        self.checks = defaultdict(list)
        self.calls = defaultdict(list)
        self.endpoints = []
        self.unknown = []
        self.visits = 0
        self.truncated = False
        self.reached = set()
        for i, f in enumerate(self.facts):
            kind = f["kind"]
            if f["status"] == "UNKNOWN":
                self.issue(i, f["reason"])
            if kind == "dependency":
                self.dependencies[f.get("scope", f["source"])].append(i)
            elif kind in ("role", "error", "except"):
                self.checks[f["source"]].append(i)
            elif kind == "middleware" and "owner" in f:
                self.middleware[f["owner"]].append(i)
            elif kind == "error_handler" and "owner" in f:
                self.handlers[f["owner"]].append(i)
            elif f["status"] != "UNKNOWN":
                if kind == "app":
                    self.apps.append(i)
                elif kind == "router":
                    self.routers[f["source"]] = i
                elif kind in ("route", "include"):
                    self.children[f["owner"]].append(i)
        for edge in graph["edges"]:
            if edge["kind"] == "calls":
                self.calls[edge["source"]].append(edge)

    def issue(self, index, reason):
        self.unknown.append(dict(fact=index, reason=reason, status="UNKNOWN"))

    def inspect(self, via, middleware, handler):
        """Keep parameter dependencies distinct from ordinary static calls."""
        pending = deque([handler])
        dependencies, checks, calls = set(), set(), []
        for i in via:
            dependencies.update(self.dependencies[self.facts[i]["site"]])
        pending.extend(self.facts[i]["target"] for i in sorted(dependencies) + middleware
                       if "target" in self.facts[i])
        visited = set()
        while pending:
            source = pending.popleft()
            if source in visited:
                continue
            visited.add(source)
            if len(visited) > 128:
                self.truncated = True
                self.issue(via[-1], "handler_limit")
                break
            checks.update(self.checks[source])
            for i in self.dependencies[source]:
                dependencies.add(i)
                if "target" in self.facts[i]:
                    pending.append(self.facts[i]["target"])
            for edge in self.calls[source]:
                if len(calls) >= 512:
                    self.truncated = True
                    self.issue(via[-1], "handler_limit")
                    return sorted(dependencies), sorted(checks), calls
                calls.append(edge)
                pending.append(edge["target"])
        return sorted(dependencies), sorted(checks), calls

    def walk(self, app, owner, prefix, chain, seen):
        for i in self.children[owner]:
            if self.visits >= MAX_VISITS or len(self.endpoints) >= MAX_ENDPOINTS:
                self.truncated = True
                return
            self.visits += 1
            f = self.facts[i]
            if f["kind"] == "include":
                target = f["target"]
                router = self.routers.get(target)
                if target in seen:
                    self.issue(i, "router_cycle")
                elif router is None:
                    self.issue(i, "unresolved_router")
                elif len(seen) >= MAX_DEPTH:
                    self.truncated = True
                    self.issue(i, "router_limit")
                elif f["prefix"] is None or self.facts[router]["prefix"] is None:
                    self.reached.add(target)
                    self.issue(i, "unknown_prefix")
                else:
                    self.reached.add(target)
                    path = prefix + f["prefix"] + self.facts[router]["prefix"]
                    self.walk(app, target, path, chain + [i, router], seen | {target})
                continue
            path = prefix + f["path"] if f["path"] is not None else None
            if not path:
                self.issue(i, "unknown_path")
            if not f["methods"]:
                self.issue(i, "unknown_method")
            if not path or not f["methods"]:
                continue
            service = self.nodes[app]["module"] + "::" + self.nodes[app]["name"]
            via = chain + [i]
            middleware = self.middleware[app]
            deps, checks, calls = self.inspect(via, middleware, f["target"])
            for method in f["methods"]:
                if len(self.endpoints) >= MAX_ENDPOINTS:
                    self.truncated = True
                    return
                key = "API-" + digest([service, method, path])
                self.endpoints.append(dict(id=key, service=service, app=app, handler=f["target"],
                                           method=method, path=path, status="INFERRED", via=via,
                                           middleware=middleware, error_handlers=self.handlers[app],
                                           dependencies=deps, checks=checks, calls=calls))

    def collect(self):
        for i in self.apps:
            app = self.facts[i]["source"]
            self.walk(app, app, "", [i], {app})
        if not self.truncated:
            for router, index in self.routers.items():
                if router not in self.reached:
                    self.issue(index, "unmounted_router")
        counts = Counter(e["id"] for e in self.endpoints)
        for e in self.endpoints:
            e["duplicate"] = counts[e["id"]] > 1
        self.endpoints.sort(key=lambda e: (e["service"], e["path"], e["method"], e["handler"]))


def project(data, graph, nodes, proofs):
    version = data["profile"]["parser"].get("backend")
    if version != "fastapi-1" and (version or any(n["module"].lower().endswith(".py") for n in nodes.values())):
        raise StoreError("BACKEND_UNAVAILABLE")
    require(not version or "backend" in graph)
    view = Projection(graph, nodes)
    view.collect()
    rows = view.facts + [edge for ep in view.endpoints for edge in ep["calls"]]
    ids = {row[k] for row in rows for k in ("source", "target", "owner") if k in row}
    selected = [nodes[key] for key in sorted(ids)]
    refs = {i for row in rows + selected for i in row["evidence"]}
    data["limitations"].extend([
        "Static FastAPI candidates only. Actual registration order, runtime execution and authorization were not tested.",
        "Services are application declarations. Proxies, base URLs, rewrites and frontend matches are unverified.",
        "Checks include reachable helper functions. A role comparison does not grant access.",
        "Dynamic factories, conditional registration, class dispatch and other frameworks may be absent.",
    ])
    return dict(data, facts=view.facts, endpoints=view.endpoints, unresolved=view.unknown,
                nodes=selected, evidence=[proofs[i] for i in sorted(refs)], truncated=view.truncated)


def markdown_lines(data, literal):
    nodes = {n["id"]: n for n in data["nodes"]}
    proofs = {p["id"]: p for p in data["evidence"]}
    facts = data["facts"]

    def location(f):
        p = proofs[f["site"]]
        start, end = p["lines"]
        return p["path"] + f" L{start}" + (f"–{end}" if start != end else "")

    lines = ["", f"Snapshot · {data['snapshot']} · Lane · {literal(data['lane'])}",
             f"Active · {data['active'] or 'none'} · Current lane · {literal(data['current_lane'])}",
             "", "## FastAPI candidates", "",
             f"Registrations · {len(data['endpoints'])} · Unknowns · {len(data['unresolved'])}"]
    if data["truncated"]:
        lines.append("Traversal limit reached. Results are incomplete.")
    for ep in data["endpoints"][:50]:
        handler = nodes[ep["handler"]]
        title = f"{ep['method']} {ep['path']} · {ep['service']}"
        lines += ["", "### " + literal(title), "",
                  "- Handler · " + literal(handler["module"] + "::" + handler["name"]) + " · INFERRED"]
        if ep["duplicate"]:
            lines.append("- Duplicate in this service. No winner selected.")
        for group in ("via", "middleware", "error_handlers", "dependencies", "checks"):
            for index in ep[group][:30]:
                f = facts[index]
                detail = f.get("name") or f.get("exception") or "?"
                if f["kind"] == "role":
                    detail = f["operator"] + " " + (f["role"] or "?")
                if f["kind"] == "error":
                    detail = str(f["code"] or "?")
                    if "condition" in f:
                        detail += " · " + f["branch"] + " L" + str(proofs[f["condition"]]["lines"][0])
                if f["kind"] == "error_handler":
                    detail += " · " + (f["exception"] or "?")
                if f.get("prefix"):
                    detail += " " + f["prefix"]
                fields = [f["kind"], detail, location(f), f["status"]]
                lines.append("- " + " · ".join(map(literal, fields)))
    if data["unresolved"]:
        lines += ["", "## Unresolved", ""]
        for item in data["unresolved"][:50]:
            lines.append("- " + literal(item["reason"]) + " · " + literal(location(facts[item["fact"]])))
    lines += ["", "Preview up to 50 registrations, 30 facts per group and 50 unknowns. "
              "Use JSON for call links, all saved facts and evidence hashes.", ""]
    return lines + ["- " + line for line in data["limitations"]]
