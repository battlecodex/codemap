"""Construct a bounded static witness, keeping alternatives and consumers off the main path."""
from collections import defaultdict

import frontend

MAX_ITEMS = 96
MAX_DEPTH = 12


class Trace:
    def __init__(self, catalog, index):
        self.c = catalog
        self.index = index
        self.ep = catalog.endpoints[index]
        self.row = catalog.rows[index]
        self.steps, self.alternatives, self.workers = [], [], []
        self.gaps = set()
        self.cut = False
        self.visited = set()
        self.client_maps = []
        self.sites = defaultdict(list)
        if not catalog.deep:
            self.gaps.add("structural_only")
        if self.row["truncated"]:
            self.gaps.add("site_limit")
            self.cut = True

    def add(self, group, kind, label, fact, *, extra=(), status=None, site=None):
        if len(group) >= MAX_ITEMS:
            self.cut = True
            self.gaps.add("step_limit")
            return
        refs = set(fact["evidence"])
        refs.update(extra)
        primary = site or fact.get("site") or frontend.site(fact, self.c.nodes, self.c.proofs)["id"]
        group.append(dict(order=len(group) + 1, kind=kind, label=label,
                          status=status or fact["status"], source=fact["source"],
                          site=primary, evidence=sorted(refs)))

    def client(self):
        c = self.c
        requests = c.clients[self.index]
        if len(requests) != 1:
            self.gaps.add("multiple_clients" if requests else "no_unique_ui_link")
            return
        req, = requests
        self.gaps.add("http_routing_unverified")
        path = [c.ui[j] for j in req["via"] or []]
        if not path:
            self.gaps.add("ui_route_unknown")
            edges = c.ui_edges[req["source"]]
            if len(edges) == 1:
                path = edges
        owners = set()
        for f in path:
            detail = f.get("path") or f.get("event") or c.name(f["source"])
            self.add(self.steps, f["kind"], detail + " → " + c.name(f["target"]), f)
            owners.add(f["source"])
            owners.add(f["target"])
        owners.add(req["source"])
        for owner in sorted(owners):
            self.client_maps.extend(x for x in c.controls[owner] if x["kind"] == "client_map")
            guards = [x for x in c.controls[owner] if x["kind"] == "client_guard"]
            for f in guards:
                self.add(self.alternatives, f["kind"], c.name(owner) + " · " + f["label"], f)
            for f in c.guards[owner]:
                p = frontend.site(f, c.nodes, c.proofs)
                if any(c.proofs[g["site"]]["lines"][0] == p["lines"][0] for g in guards):
                    continue
                self.add(self.alternatives, "guard", c.name(owner) + " · early " + f["exit"], f)
        self.add(self.steps, "request", req["method"] + " " + req["path"] + " · candidate", req,
                 status="INFERRED")

    def checks(self):
        c, ep = self.c, self.ep
        registration = c.be[ep["via"][-1]]
        proof = [k for i in ep["via"] for k in c.be[i]["evidence"]]
        self.add(self.steps, "endpoint", ep["method"] + " " + ep["path"] + " → " + c.name(ep["handler"]),
                 registration, extra=proof, status="INFERRED")
        if ep["duplicate"]:
            self.gaps.add("duplicate_registration")
        for j in ep["middleware"] + ep["dependencies"]:
            f = c.be[j]
            name = f.get("name") or (c.name(f["target"]) if "target" in f else "?")
            self.add(self.steps, f["kind"], f["kind"] + " · " + name, f)
            if "target" not in f:
                self.gaps.add("unresolved_" + f["kind"])
        roles = defaultdict(list)
        linked = set()
        for j in ep["checks"]:
            f = c.be[j]
            if f["kind"] == "role":
                roles[f["source"], c.proofs[f["site"]]["lines"][0]].append(f)
        for item in self.row["permissions"]:
            role, error = c.be[item["role"]], c.be[item["error"]]
            linked.update((role["site"], error["site"]))
            condition = f'role {role["operator"]} {role.get("role") or "?"}'
            self.add(self.alternatives, "permission",
                     f'{condition} · {item["branch"]} → HTTP {error.get("code") or "?"} raised',
                     error, extra=role["evidence"])
        for owner in sorted({key[0] for key in roles}):
            for branch in sorted(c.controls[owner], key=lambda b: c.proofs[b["site"]]["lines"]):
                if branch["kind"] != "branch" or branch["preceding"] is None:
                    continue
                matches = roles.get((owner, branch["condition_line"]), ())
                earlier = [roles.get((owner, line), ()) for line in branch["preceding"]]
                if len(matches) != 1 or any(len(group) != 1 for group in earlier):
                    continue
                role, = matches
                if branch["label"] == branch["side"]:
                    continue
                linked.add(role["site"])
                conditions, refs = [], set(role["evidence"])
                for (previous,) in earlier:
                    conditions.append(f'not (role {previous["operator"]} {previous.get("role") or "?"})')
                    refs.update(previous["evidence"])
                condition = f'role {role["operator"]} {role.get("role") or "?"}'
                conditions.append(condition if branch["side"] == "then" else f"not ({condition})")
                self.add(self.alternatives, "decision",
                         " and ".join(conditions) + " → " + branch["label"],
                         branch, extra=refs, status="INFERRED")
        for j in ep["checks"]:
            f = c.be[j]
            if f["site"] in linked:
                continue
            if f["kind"] == "error":
                label = f'HTTP {f.get("code") or "?"} raised'
            elif f["kind"] == "role":
                label = f'role {f["operator"]} {f.get("role") or "?"} · outcome unknown'
            else:
                label = "except " + (f.get("exception") or "?")
            self.add(self.alternatives, f["kind"], c.name(f["source"]) + " · " + label, f)

    def collect(self):
        c = self.c
        for edge in self.ep["calls"]:
            local = [p for p in edge["evidence"] if c.proofs[p].get("role") == "call"
                     and c.proofs[p]["path"] == c.nodes[edge["source"]]["module"]]
            for site in local:
                self.sites[edge["source"]].append(dict(edge, site=site))
        for i in self.row["data"]:
            f = c.db[i]
            self.sites[f["source"]].append(f)
        for i in self.row["events"]:
            f = c.events[i]
            self.sites[f["source"]].append(dict(f, index=i))

    def visit(self, owner, trail, alternative=False):
        c = self.c
        if owner in trail:
            self.gaps.add("cycle")
            return
        if len(trail) >= MAX_DEPTH or len(self.visited) >= MAX_ITEMS:
            self.gaps.add("traversal_limit")
            self.cut = True
            return
        if owner in self.visited:
            self.gaps.add("repeated_callee")
            return
        self.visited.add(owner)
        regions = []
        sites = self.sites[owner]
        for f in c.controls[owner]:
            if f["kind"] in ("branch", "catch"):
                regions.append(f)
            if f["kind"] == "return":
                sites.append(f)
        def key(f):
            return c.proofs[f["site"]]["lines"][0], f["kind"] == "return", f["site"]
        for f in sorted(sites, key=key):
            site, kind = f["site"], f["kind"]
            line = c.proofs[site]["lines"][0]
            branch = next((b for b in regions if c.proofs[b["site"]]["lines"][0] <= line
                           <= c.proofs[b["site"]]["lines"][1]), None)
            other = alternative or branch is not None or f.get("operation") == "rollback"
            group = self.alternatives if other else self.steps
            if len(group) >= MAX_ITEMS:
                self.cut = True
                self.gaps.add("step_limit")
                break
            if kind == "calls":
                label = c.name(owner) + " → " + c.name(f["target"])
            elif kind == "return":
                label = c.name(owner) + " · " + f["label"]
            elif kind == "publish":
                label = "Publish · " + (f.get("topic") or "?")
                if f.get("queue"):
                    label += " · queue " + f["queue"]
            elif kind == "external":
                label = f["method"] + " " + (f.get("host") or "?")
            else:
                label = " · ".join(str(x) for x in (kind, f.get("operation"), f.get("table")) if x)
            if branch:
                label = branch["label"] + " · " + label
            self.add(group, kind, label, f, extra=branch["evidence"] if branch else ())
            if kind == "calls":
                self.visit(f["target"], trail | {owner}, other)
            if kind == "publish":
                link = c.matches.get(f["index"])
                if link:
                    worker = c.events[link["consumer"]]
                    self.add(self.workers, "consumer", (f.get("topic") or "?") + " → " + c.name(worker["source"]),
                             worker, extra=link["evidence"], status="INFERRED")
                else:
                    self.gaps.add(c.missing.get(f["index"], "unknown_consumer"))
                self.gaps.add("delivery_unverified")
            if f.get("reason") and f["status"] == "UNKNOWN":
                self.gaps.add(f["reason"])


def trace(catalog, index):
    t = Trace(catalog, index)
    t.client()
    t.checks()
    t.collect()
    t.visit(t.ep["handler"], set())
    for f in t.client_maps:
        t.add(t.steps, "client_map", f["label"] + " · binding unverified", f, status="INFERRED")
        t.gaps.add("response_binding_unverified")
    entry = catalog.candidate(index)
    return dict(entry, status="INFERRED", steps=t.steps, alternatives=t.alternatives,
                async_candidates=t.workers, gaps=sorted(t.gaps), delivery=None, consumption=None,
                truncated=t.cut, execution=None)
