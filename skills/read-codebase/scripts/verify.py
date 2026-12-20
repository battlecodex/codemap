"""Read-only verification of one version against the current safe inventory."""
from collections import defaultdict
import re

import backend
import baseline
import git_metadata
import snapshot_store as store

MAX_SAMPLE = 100
ROUTE = re.compile(r"(GET|POST|PUT|PATCH|DELETE|HEAD|OPTIONS) +(/[A-Za-z0-9_./{}:-]{0,255})")
MESSAGES = {
    "STALE_EVIDENCE": "Saved content or scope differs from the current inventory.",
    "CONFLICTS_FOUND": "Review possible conflicts in saved registrations or matching documentation.",
    "INCOMPLETE_INVENTORY": "Some inputs could not be checked. Freshness is unknown.",
    "INPUT_UNSTABLE": "Inputs or Git identity changed during verification. Retry on stable files.",
}


class Sources:
    def __init__(self, saved, routes):
        self.saved, self.routes = saved, routes
        self.lines = {}
        self.docs = []
        self.cut = False

    def inspect(self, entry, text):
        path = entry["path"]
        if self.saved.get(path) != entry["hash"]:
            return
        self.lines[path] = max(1, text.count("\n") + int(not text.endswith("\n")))
        if entry["language"] != "Markdown" or not self.routes:
            return
        for line, value in enumerate(text.split("\n"), 1):
            match = ROUTE.fullmatch(value.strip().strip("`"))
            if not match:
                continue
            method, route = match.groups()
            if route in self.routes and method not in self.routes[route]:
                if len(self.docs) == MAX_SAMPLE:
                    self.cut = True
                    return
                self.docs.append(dict(kind="documented_method", path=route, method=method,
                                      sites=list(self.routes[route].values()),
                                      registered=sorted(self.routes[route]), document=path,
                                      line=line, hash=entry["hash"], status="INFERRED"))


def references(manifest):
    graph = manifest["graph"]
    try:
        nodes, proofs = store.validate_graph(graph, manifest["files"])
        for key, p in proofs.items():
            store.require(key == "E-" + store.digest({k: v for k, v in p.items() if k != "id"}))
        for node in nodes.values():
            store.require(all(proofs[i]["path"] == node["module"] for i in node["evidence"]))
        return nodes, proofs
    except (store.StoreError, KeyError, TypeError, AttributeError, ValueError, IndexError):
        raise store.StoreError("BROKEN_REFERENCE") from None


def registrations(m, nodes, proofs, gaps):
    routes, duplicates = defaultdict(dict), []
    if m["profile"]["depth"] == "inventory":
        gaps.add("inventory_only")
        return routes, duplicates
    if not m["profile"]["parser"].get("backend"):
        gaps.add("no_backend_extraction")
        return routes, duplicates
    view = backend.project(dict(profile=m["profile"], limitations=[]), m["graph"], nodes, proofs)
    if view["truncated"]:
        gaps.add("incomplete_catalog")
    if view["unresolved"]:
        gaps.add("unresolved_backend")
    for ep in view["endpoints"]:
        if not view["truncated"]:
            routes[ep["path"]].setdefault(ep["method"], proofs[view["facts"][ep["via"][-1]]["site"]])
        if ep["duplicate"]:
            p = proofs[view["facts"][ep["via"][-1]]["site"]]
            duplicates.append(dict(kind="duplicate_registration", service=ep["service"],
                                   method=ep["method"], path=ep["path"], site=p, status="INFERRED"))
    return routes, duplicates


def check(root, m, active, lane, git, *, trace_changes=False):
    store.require(m["profile"]["depth"] in ("inventory", "structural", "deep"))
    nodes, proofs = references(m)
    saved = {f["path"]: f["hash"] for f in m["files"]}
    store.require(all(re.fullmatch("[0-9a-f]{64}", h) for h in saved.values()))
    gaps, codes = set(), []
    routes, conflicts = registrations(m, nodes, proofs, gaps)
    sources = Sources(saved, routes)
    result, profile = baseline.capture(root, sources)
    data = {key: m[key] for key in ("project", "lane", "snapshot", "graph_hash", "config_hash",
                                     "manifest_hash", "coverage")}
    data.update(active=active, current_lane=lane, depth=m["profile"]["depth"], integrity="ok",
                freshness="unknown", scope_changed=None, changes=None, evidence_count=len(proofs),
                stale_evidence=None, unavailable_sources=[], truncated=False,
                limitations=["Comparison uses the current safe working tree. No historical checkout or repair.",
                             "Conflict checks cover duplicate FastAPI registrations and standalone Markdown "
                             "method/path lines in hash-matched files. Runtime behavior remains unverified."])
    if result["status"] != "ok":
        codes.append("INCOMPLETE_INVENTORY")
    elif (result, profile) != baseline.capture(root) or git_metadata.current(root) != (lane, git):
        codes.append("INPUT_UNSTABLE")
    else:
        current = {f["path"]: f["hash"] for f in result["data"]["files"]}
        changed = {p for p in saved.keys() & current.keys() if saved[p] != current[p]}
        missing = saved.keys() - current.keys()
        affected = changed | missing
        if trace_changes and affected and m["profile"]["depth"] != "inventory":
            import changes
            reverse = defaultdict(set)
            changes.dependencies(m["graph"], reverse)
            paths = changes.consumers(reverse, set(affected), affected)
            data.update(dependents=paths[:MAX_SAMPLE], dependent_count=len(paths))
        counts = dict(changed=len(changed), added=len(current.keys() - saved.keys()), unavailable=len(missing))
        scope = profile["scope"] != m["profile"]["scope"]
        if scope or any(counts.values()):
            codes.append("STALE_EVIDENCE")
        stale = 0
        for proof in proofs.values():
            if proof["path"] in affected:
                stale += 1
            elif proof["lines"][1] > sources.lines[proof["path"]]:
                raise store.StoreError("BROKEN_REFERENCE")
        sample = [dict(path=p, reason="hash_changed" if p in changed else "absent_or_excluded",
                       saved_hash=saved[p]) for p in sorted(affected)[:MAX_SAMPLE]]
        data.update(changes=counts, scope_changed=scope, stale_evidence=stale,
                    freshness="stale" if codes else "current", unavailable_sources=sample,
                    truncated=len(affected) > MAX_SAMPLE or sources.cut)
        conflicts.extend(sources.docs)
    if conflicts:
        codes.append("CONFLICTS_FOUND")
    if lane != m["lane"]:
        gaps.add("different_lane")
    data.update(conflicts=conflicts[:MAX_SAMPLE], gaps=sorted(gaps))
    data["truncated"] |= len(conflicts) > MAX_SAMPLE or "incomplete_catalog" in gaps
    return dict(schema=1, operation="verify", status="partial" if codes else "ok", data=data,
                diagnostics=[dict(code=c, message=MESSAGES[c]) for c in codes])
