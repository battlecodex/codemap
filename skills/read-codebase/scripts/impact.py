"""Read-only change planning from one verified graph. Never mix version histories."""
from collections import defaultdict, deque
import re

import layers
from snapshot_store import StoreError

MAX_DEPTH = 12
MAX_VISITS = 10000
MAX_ROWS = 100
TEST_PATH = re.compile(r"(?:^|/)(?:tests?/|__tests__/|test_[^/]+\.py$|[^/]+_test\.py$|"
                       r"[^/]+\.(?:test|spec)\.[cm]?tsx?$)", re.I)


def scope(graph, nodes, focus):
    """A module or class includes its declarations. A function means just that function."""
    roots = {focus}
    if nodes[focus]["kind"] in ("module", "class"):
        children = defaultdict(list)
        for edge in graph["edges"]:
            if edge["kind"] == "declares":
                children[edge["source"]].append(edge["target"])
        pending = [focus]
        while pending:
            for child in children[pending.pop()]:
                if child not in roots:
                    roots.add(child)
                    pending.append(child)
    return roots


def reverse_paths(roots, incoming, nodes, limits, *, local):
    """One shortest witness per source. Paths run from consumer to changed dependency."""
    queue = deque(sorted(roots))
    found = {key: dict(path=[key], kinds=[], evidence=[]) for key in roots}
    visits = 0
    while queue:
        target = queue.popleft()
        tail = found[target]
        for edge in incoming.get(target, ()):
            if local and edge["kind"] != "calls":
                continue
            visits += 1
            if visits > MAX_VISITS:
                limits.add("edge_visits")
                return
            source = edge["source"]
            if source in found:
                continue
            if len(tail["kinds"]) >= MAX_DEPTH:
                limits.add("depth")
                continue
            if len(found) - len(roots) >= MAX_ROWS:
                limits.add("callers" if local else "relations")
                return
            row = dict(source=source, module=nodes[source]["module"], status="INFERRED",
                       path=[source] + tail["path"], kinds=[edge["kind"]] + tail["kinds"],
                       distance=len(tail["path"]), evidence=sorted(set(edge["evidence"] + tail["evidence"])))
            found[source] = row
            queue.append(source)
            yield row


def tests(callers, related, references, limits):
    """Prefer a call witness over weaker links in the same test file."""
    by_file = {}
    for rows, basis in ((callers, "calls"), (related, "binding"), (references, "import_only")):
        for row in rows:
            path = row["module"]
            if path in by_file or not TEST_PATH.search(path):
                continue
            if len(by_file) >= MAX_ROWS:
                limits.add("test_candidates")
                break
            by_file[path] = dict(row, basis=basis, executed=None)
    return list(by_file.values())


def project(data, graph, nodes, proofs, focus):
    roots = scope(graph, nodes, focus)
    limits, gaps = set(), set()
    selected = {focus}
    refs = set()

    references, incoming = [], defaultdict(list)
    for edge in graph["edges"]:
        kind, src, dst = edge["kind"], edge["source"], edge["target"]
        if kind == "calls":
            incoming[dst].append(edge)
        elif kind in ("imports", "reexports") and dst in roots and src not in roots:
            if len(references) >= MAX_ROWS:
                limits.add("references")
                continue
            references.append(dict(source=src, module=nodes[src]["module"], path=[src, dst],
                                   kinds=[kind], distance=1, status=edge["status"], evidence=edge["evidence"]))
    for group, kinds in (("database", {"read", "write", "foreign_key", "relationship"}),
                         ("backend", {"dependency"}), ("frontend", {"event", "renders"})):
        for f in graph.get(group, ()):
            if "target" in f and f["kind"] in kinds and f["status"] != "UNKNOWN":
                incoming[f["target"]].append(f)
    # Call-only paths remain visible even when a shorter, non-call relation exists.
    callers = list(reverse_paths(roots, incoming, nodes, limits, local=True))
    reached = roots | {r["source"] for r in callers}
    related = [r for r in reverse_paths(roots, incoming, nodes, limits, local=False)
               if r["source"] not in reached and any(k != "calls" for k in r["kinds"])]
    reached.update(r["source"] for r in related)
    for row in callers + related + references:
        selected.update(row["path"])
        refs.update(row["evidence"])

    try:
        view = layers.project(dict(profile=data["profile"], limitations=[]), graph, nodes, proofs)
    except StoreError as exc:
        if exc.args[0] not in {"BACKEND_UNAVAILABLE", "DATABASE_UNAVAILABLE",
                               "EVENTS_UNAVAILABLE", "FRONTEND_UNAVAILABLE"}:
            raise
        view = None
        gaps.add(exc.args[0])
    boundaries = dict(contracts=[], http_candidates=[], async_candidates=[])
    if view is not None:
        from impact_boundaries import collect
        collect(view, reached, boundaries, selected, refs, limits, gaps, MAX_ROWS)

    candidates = tests(callers, related, references, limits)
    plan = [dict(status="PLANNED", action="review_target", evidence=nodes[focus]["evidence"])]
    for row in candidates:
        plan.append(dict(status="PLANNED", action="review_test" if row["basis"] == "import_only" else "run_test",
                         module=row["module"], evidence=row["evidence"]))
    for group, action in (("contracts", "check_api"), ("http_candidates", "verify_client_and_routing"),
                          ("async_candidates", "verify_message_contract")):
        for i, row in enumerate(boundaries[group]):
            plan.append(dict(status="PLANNED", action=action, group=group, index=i, evidence=row["evidence"]))

    unresolved = []
    for f in graph["unresolved"]:
        if f["source"] in reached:
            if len(unresolved) >= MAX_ROWS:
                limits.add("unresolved")
                break
            unresolved.append(f)
            selected.add(f["source"])
            refs.update(f["evidence"])
    if unresolved:
        gaps.add("unresolved_links")
    if not candidates:
        gaps.add("no_linked_tests_found")

    rows = [nodes[key] for key in sorted(selected)]
    refs.update(p for n in rows for p in n["evidence"])
    data["limitations"].append("Dynamic dispatch, excluded files and incomplete bindings can hide consumers. "
                               "A test path does not establish coverage or an executed test.")
    return dict(data, focus=focus, scope_size=len(roots),
                direct_callers=[r for r in callers if r["distance"] == 1],
                transitive=[r for r in callers if r["distance"] > 1],
                related=related, references=references, test_candidates=candidates,
                plan=dict(status="PLANNED", target=focus, action="change", applied=False, checks=plan),
                assumptions=[
                    "The selected declaration or module may change. No change is asserted.",
                    "Static callers may depend on its behavior. Imports alone do not establish calls.",
                    "Method and path cannot confirm HTTP routing. A worker declaration cannot confirm delivery.",
                ],
                unresolved=unresolved, gaps=sorted(gaps), truncated=bool(limits),
                limits=dict(depth=MAX_DEPTH, visits_per_walk=MAX_VISITS, rows=MAX_ROWS, reached=sorted(limits)),
                nodes=rows, evidence=[proofs[key] for key in sorted(refs)], **boundaries)
