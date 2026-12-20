"""Evidence retrieval over one saved graph. Never persist or echo the user's question."""
import re

import flow
from flow_trace import trace
from snapshot_store import StoreError, canonical

FILLER = set("""what who whom where which how why can could may does do did is are the of to for in
                this that from by on about please siapa yang apa di mana dimana bagaimana kenapa
                boleh bisa untuk dari ke dan ini itu jelaskan saja pada fungsi function""".split())
CALLERS = {"call", "caller", "memanggil", "pemanggil", "panggil"}
ACCESS = {"access", "authorize", "permission", "role", "akses", "izin", "hak", "allowed"}
ACTION = {"melihat": "list", "view": "list", "see": "list", "read": "list", "membuat": "create"}
MAX_ROWS = 100


class Context:
    """Commit whole records with all node and evidence dependencies or none at all."""
    def __init__(self, budget, nodes, proofs):
        self.nodes, self.proofs = nodes, proofs
        self.body = dict(nodes=[], edges=[], facts=[], evidence=[])
        self.ids, self.refs = set(), set()
        self.limit = budget
        self.cut = False
        self.used = len(canonical(self.body))

    def add(self, node, group=None, row=None):
        keys = {node}
        if row and "target" in row:
            keys.add(row["target"])
        new = [self.nodes[k] for k in sorted(keys - self.ids)]
        refs = {p for n in new for p in n["evidence"]}
        if row:
            refs.update(row["evidence"])
        additions = dict(nodes=new, evidence=[self.proofs[p] for p in sorted(refs - self.refs)])
        if group:
            additions[group] = [row]
        cost = 0
        for name, items in additions.items():
            if items:
                cost += len(canonical(items)) - 2 + int(bool(self.body[name]))
        if self.used + cost > self.limit:
            self.cut = True
            return False
        for name, items in additions.items():
            self.body[name].extend(items)
        self.used += cost
        self.ids.update(keys)
        self.refs.update(refs)
        return True


def anchors(nodes, text, tokens):
    if text in nodes:
        return [text]
    exact, loose = [], []
    for key, n in nodes.items():
        name = n["name"]
        if text in (name, n["module"] + "::" + name) or (
                n["kind"] != "module" and text == name.rsplit(".", 1)[-1]):
            exact.append(key)
        elif tokens and n["kind"] != "module" and tokens in (
                flow.words(name), flow.words(name.rsplit(".", 1)[-1])):
            loose.append(key)
    return exact or loose


def endpoints(catalog, text, tokens):
    matched = catalog.select(text)
    if matched or not tokens or "/" in text:
        return matched
    matches = []
    for i, ep in enumerate(catalog.endpoints):
        path = flow.words(ep["path"])
        verb = flow.ACTIONS.get(ep["method"], ep["method"].casefold())
        if tokens in (path, (verb, *path), flow.words(catalog.name(ep["handler"]))):
            matches.append(i)
    return matches


def policy_edges(endpoint, rows):
    """Backend calls are breadth-first. Keep one witness to each policy owner."""
    parent = {}
    for edge in endpoint["calls"]:
        parent.setdefault(edge["target"], edge)
    selected = set()
    for fact in rows:
        key = fact["source"]
        while key in parent and key not in selected and key != endpoint["handler"]:
            selected.add(key)
            key = parent[key]["source"]
    return [edge for key, edge in parent.items() if key in selected]


def project(data, graph, nodes, proofs, question, budget):
    text = " ".join(question.split())
    ctx = Context(budget, nodes, proofs)
    gaps = {"runtime_unverified"}
    tokens = flow.words(text)
    incoming = bool(CALLERS.intersection(tokens))
    access = bool(ACCESS.intersection(tokens) or {"boleh", "may", "can"}.intersection(tokens))
    ignored = FILLER | CALLERS | ACCESS
    terms = tuple(ACTION.get(t, t) for t in tokens if t not in ignored)
    # A qualified selector or explicit path must never silently fall back to a different module.
    selector = text
    if incoming:
        selector = re.sub(r"^(?:who calls|siapa (?:yang )?memanggil) +", "", text, flags=re.I).rstrip("?")
    symbols = anchors(nodes, selector, ())
    if not symbols and incoming and "::" not in text and "/" not in text:
        symbols = anchors(nodes, text, terms)
    routes = []
    if not symbols and not incoming and "::" not in text:
        try:
            catalog = flow.Catalog(data["profile"], graph, nodes, proofs)
            routes = endpoints(catalog, text, terms)
            if catalog.incomplete:
                gaps.add("incomplete_catalog")
                ctx.cut = True
        except StoreError as exc:
            if not exc.args[0].endswith("_UNAVAILABLE"):
                raise
            gaps.add(exc.args[0])
    if not symbols and not routes and not incoming and "::" not in text and "/" not in text:
        symbols = anchors(nodes, text, terms)
        if symbols and access:
            gaps.add("authorization_unknown")
    count = len(symbols) + len(routes)
    kind = "symbol" if symbols else "endpoint" if routes else None
    reason = None
    if not count:
        reason = "no_match"
    elif count > 1 or "incomplete_catalog" in gaps:
        reason = "ambiguous" if count > 1 else "incomplete_catalog"
        for key in symbols[:10] or [catalog.endpoints[i]["handler"] for i in routes[:10]]:
            ctx.add(key)
        ctx.cut |= count > 10
    elif routes:
        index = routes[0]
        result = trace(catalog, index)
        gaps.update(result["gaps"])
        ctx.cut |= result["truncated"]
        rows = [dict(f, group=g) for g in flow.GROUPS for f in result[g]]
        priority = {"endpoint": 0, "decision": 1, "permission": 1, "role": 1, "dependency": 2}
        rows.sort(key=lambda f: priority.get(f["kind"], 3))
        endpoint = catalog.endpoints[index]
        handler = endpoint["handler"]
        if access:
            rows = [f for f in rows if f["kind"] in priority or f["kind"] in ("middleware", "error")]
        if ctx.add(handler):
            for f in rows:
                if not ctx.add(f["source"], "facts", f) and f["kind"] == "endpoint":
                    break
        if access and ctx.body["facts"]:
            for edge in policy_edges(endpoint, ctx.body["facts"]):
                ctx.add(edge["source"], "edges", edge)
        if not ctx.body["facts"]:
            reason = "budget_exhausted"
        elif access and not any(f["kind"] in ("decision", "permission", "role") for f in ctx.body["facts"]):
            reason = "authorization_unknown"
            gaps.add("authorization_unknown")
    else:
        focus = symbols[0]
        if not ctx.add(focus):
            reason = "budget_exhausted"
        else:
            edges = [e for e in graph["edges"] if
                     (e["target"] == focus and e["kind"] == "calls" if incoming
                      else focus in (e["source"], e["target"]))]
            edges.sort(key=lambda e: e["kind"] != "calls")
            if incoming and not edges:
                reason = "no_bound_callers"
            if any(u["source"] == focus for u in graph["unresolved"]):
                gaps.add("unresolved_links")
            ctx.cut |= len(edges) > MAX_ROWS
            for edge in edges[:MAX_ROWS]:
                ctx.add(edge["source"], "edges", edge)
            if edges and not ctx.body["edges"]:
                reason = "budget_exhausted"
    if reason:
        gaps.add(reason)
    return dict(data, focus_kind=kind, matches=count, reason=reason, context=ctx.body,
                budget=dict(max_bytes=budget, used_bytes=ctx.used), gaps=sorted(gaps),
                truncated=ctx.cut, status="UNKNOWN" if reason else "INFERRED")
