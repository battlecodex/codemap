"""Select a saved, bounded endpoint trace. No source reads, query logging or model calls."""
from collections import defaultdict
import re

import layers
from snapshot_store import require, validate_graph

MAX_FLOWS = 20
GROUPS = ("steps", "alternatives", "async_candidates")
ALIASES = {"daftar": "list", "list": "list", "get": "list", "lihat": "list",
           "buat": "create", "tambah": "create", "post": "create",
           "ubah": "update", "hapus": "delete", "tiket": "ticket"}
ACTIONS = {"GET": "list", "POST": "create", "PUT": "update", "PATCH": "update", "DELETE": "delete"}


def words(text):
    tokens = re.findall(r"[^\W_]+", re.sub(r"([a-z])([A-Z])", r"\1 \2", text).casefold())
    return tuple(ALIASES.get(t, t.removesuffix("s") if len(t) > 3 and not t.endswith("ss") else t)
                 for t in tokens if t not in ("a", "an", "the"))


class Catalog:
    def __init__(self, profile, graph, nodes, proofs):
        self.deep = profile["depth"] == "deep"
        if self.deep:
            require(profile["parser"].get("control") == "control-1" and "control" in graph)
        data = layers.project(dict(profile=profile, limitations=[]), graph, nodes, proofs)
        self.nodes, self.proofs = nodes, proofs
        self.rows = data["contracts"]
        self.truncated = data["truncated"]
        views = data["layers"]
        self.ui = views["frontend"]["facts"]
        self.be = views["backend"]["facts"]
        self.endpoints = views["backend"]["endpoints"]
        self.incomplete = views["backend"]["truncated"]
        self.db = views["database"]["facts"]
        self.events = views["events"]["facts"]
        self.matches = {c["publisher"]: c for c in views["events"]["candidates"]}
        self.missing = {u["fact"]: u["reason"] for u in views["events"]["unresolved"]}
        self.controls = defaultdict(list)
        self.clients = defaultdict(list)
        self.ui_edges = defaultdict(list)
        self.guards = defaultdict(list)
        for f in graph.get("control", ()):
            self.controls[f["source"]].append(f)
        for item in data["clients"]:
            if item["contract"] is not None:
                self.clients[item["contract"]].append(self.ui[item["request"]])
        for f in self.ui:
            if f["kind"] == "calls":
                self.ui_edges[f["target"]].append(f)
            elif f["kind"] == "guard":
                self.guards[f["source"]].append(f)

    def name(self, key):
        return self.nodes[key]["name"]

    def candidate(self, i):
        ep = self.endpoints[i]
        return dict(service=ep["service"], method=ep["method"], path=ep["path"],
                    handler=self.name(ep["handler"]), evidence=self.be[ep["via"][-1]]["evidence"])

    def select(self, text):
        """Exact selectors win. No fuzzy winner when multiple services share a path."""
        key = " ".join(text.split())
        exact, inferred = [], []
        query = words(key)
        for i, ep in enumerate(self.endpoints):
            route = ep["method"] + " " + ep["path"]
            names = {route, ep["service"] + " " + route, ep["path"], self.name(ep["handler"]), ep["handler"]}
            for request in self.clients[i]:
                names.add(self.name(request["source"]))
                callers = self.ui_edges[request["source"]]
                if not request["via"] and len(callers) == 1:
                    names.add(self.name(callers[0]["source"]))
                for j in request["via"] or []:
                    f = self.ui[j]
                    names.add(self.name(f["target"]))
                    if f.get("event"):
                        names.add(f["event"])
            for j in self.rows[i]["events"]:
                if self.events[j].get("topic"):
                    names.add(self.events[j]["topic"])
            if key in names:
                exact.append(i)
            elif query and "/" not in key and (
                    query == words(ACTIONS.get(ep["method"], ep["method"]) + " " + ep["path"])
                    or query == words(self.name(ep["handler"]))):
                inferred.append(i)
        return exact or inferred

    def build(self, term=None):
        from flow_trace import trace
        indexes = list(range(len(self.endpoints))) if term is None else self.select(term)
        reason = None
        if not indexes:
            reason = "no_match" if term is not None else "no_supported_endpoint"
        elif term is not None and len(indexes) != 1:
            reason = "ambiguous_flow"
        elif term is not None and self.incomplete:
            reason = "incomplete_catalog"
        selected = indexes[:MAX_FLOWS]
        flows = [] if reason else [trace(self, i) for i in selected]
        return dict(flows=flows, candidates=[self.candidate(i) for i in selected], reason=reason,
                    matches=len(indexes), truncated=self.truncated or len(indexes) > MAX_FLOWS
                    or any(f["truncated"] for f in flows))


def overview(profile, graph, files):
    """Prepare before publication so a failed deep projection never advances the pointer."""
    nodes, proofs = validate_graph(graph, files)
    return Catalog(profile, graph, nodes, proofs).build()


def project(data, graph, nodes, proofs, term):
    result = Catalog(data["profile"], graph, nodes, proofs).build(term)
    records = result["candidates"] + [s for f in result["flows"] for k in GROUPS for s in f[k]]
    refs = {i for s in records for i in s["evidence"]}
    data.update(result, evidence=[proofs[i] for i in sorted(refs)])
    data["limitations"].append("Only supported FastAPI registrations are entry points. "
                               "A match does not establish deployment, execution or a business guarantee.")
    return data
