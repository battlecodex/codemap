"""Read-only graph views. Only explicit file export writes outside the index."""
from collections import defaultdict, deque
import re
import sqlite3

import baseline
import git_metadata
from inventory import link
import snapshot_store as store


MESSAGES = {
    **baseline.MESSAGES,
    "NO_BASELINE": "No active snapshot. Run read with --profile structural first.",
    "SNAPSHOT_NOT_FOUND": "The requested snapshot does not exist in this project.",
    "GRAPH_UNAVAILABLE": "This inventory snapshot has no structural graph. Select a structural snapshot.",
    "CALLS_UNAVAILABLE": "This snapshot predates call extraction. Use a newer structural read.",
    "FRONTEND_UNAVAILABLE": "This snapshot has no supported frontend extraction. Select a new structural read.",
    "BACKEND_UNAVAILABLE": "This Python snapshot lacks supported backend extraction. Select a newer structural read.",
    "DATABASE_UNAVAILABLE": "This snapshot lacks supported database extraction. Select a newer structural read.",
    "EVENTS_UNAVAILABLE": "This snapshot lacks supported events extraction. Select a newer structural read.",
    "SYMBOL_NOT_FOUND": "No matching node in this snapshot. Use graph search.",
    "AMBIGUOUS_SYMBOL": "Multiple matches. Use graph search and select a node ID or module::name.",
    "PROJECT_MISMATCH": "This snapshot belongs to a different project.",
    "EXPORT_EXISTS": "The export destination already exists. Existing files were preserved.",
    "EXPORT_FAILED": "Could not save the external graph or viewer. Check for incomplete output.",
    "BROKEN_REFERENCE": "A graph reference, proof ID or source range is inconsistent. No repair attempted.",
}
MAX_VISITS = 10000


def load(root, output, project, lane, requested, *, allow_inventory=False):
    with store.readonly(root, output, project) as db:
        active = store.pointer(db, lane) if db is not None else None
        selected = requested or active
        if not selected:
            raise store.StoreError("NO_BASELINE")
        store.require(re.fullmatch(r"S(?:[0-9]{3}|[1-9][0-9]{3,})", selected) and selected != "S000")
        if requested and (db is None or not db.execute(
                "SELECT 1 FROM snapshots WHERE id=?", (requested,)).fetchone()):
            raise store.StoreError("SNAPSHOT_NOT_FOUND")
        m = store.load_manifest(db, selected, include_graph=True)
    if m["project"] != project:
        raise store.StoreError("PROJECT_MISMATCH")
    if not requested:
        store.require(m["lane"] == lane)
    if not allow_inventory and m["profile"]["depth"] not in ("structural", "deep"):
        raise store.StoreError("GRAPH_UNAVAILABLE")
    return m, active


def select(nodes, term):
    if term in nodes:
        return term
    matches = [i for i, n in nodes.items() if term in (n["name"], n["module"] + "::" + n["name"])
               or (n["kind"] != "module" and term == n["name"].rsplit(".", 1)[-1])]
    if len(matches) != 1:
        raise store.StoreError("AMBIGUOUS_SYMBOL" if matches else "SYMBOL_NOT_FOUND")
    return matches[0]


def shortest(edges, start, end, depth):
    """Return a shortest directed path, including zero hops and explicit cutoffs."""
    outgoing = defaultdict(list)
    for edge in edges:
        outgoing[edge["source"]].append(edge)
    queue = deque([(start, 0)])
    previous = {start: None}
    visits = 0
    cut = False
    while queue:
        current, distance = queue.popleft()
        if current == end:
            path, links = [end], []
            while previous[current] is not None:
                links.append(previous[current])
                current = links[-1]["source"]
                path.append(current)
            return path[::-1], links[::-1], False
        for edge in outgoing[current]:
            visits += 1
            if visits > MAX_VISITS:
                return None, [], True
            target = edge["target"]
            if target in previous:
                continue
            if distance >= depth:
                cut = True
                continue
            previous[target] = edge
            if target == end:
                queue.clear()
                queue.append((target, distance + 1))
                break
            queue.append((target, distance + 1))
    return None, [], cut


def view(manifest, active, mode, terms, size):
    graph = manifest["graph"]
    nodes, proofs = store.validate_graph(graph, manifest["files"])
    profile = manifest["profile"]
    limits = ["Static evidence from the selected snapshot. Current source and runtime were not checked."]
    if not isinstance(profile["resolver"], dict):
        limits.append("This snapshot predates local import resolution.")
    if not profile["parser"].get("calls"):
        if mode in ("callers", "impact"):
            raise store.StoreError("CALLS_UNAVAILABLE")
        limits.append("This snapshot predates call extraction.")
    data = {k: manifest[k] for k in ("project", "lane", "snapshot", "graph_hash", "coverage", "profile")}
    data.update(active=active, mode=mode, limitations=limits, truncated=False,
                totals={k: len(graph[k]) for k in ("nodes", "edges", "unresolved")})
    if mode == "export":
        return dict(data, graph=graph)
    if mode == "ask":
        from ask import project
        return project(data, graph, nodes, proofs, *terms[0])
    if mode == "impact":
        from impact import project
        return project(data, graph, nodes, proofs, select(nodes, terms[0]))
    if mode == "flow":
        from flow import project
        return project(data, graph, nodes, proofs, terms[0])
    if mode == "layers":
        from layers import project
        return project(data, graph, nodes, proofs)
    if mode == "events":
        from events import project
        return project(data, graph, nodes, proofs)
    if mode == "database":
        from database import project
        return project(data, graph, nodes, proofs)
    if mode == "backend":
        from backend import project
        return project(data, graph, nodes, proofs)
    if mode == "frontend":
        from frontend import project
        return project(data, graph, nodes, proofs)
    if mode == "architecture":
        from architecture import project_views
        return project_views(data, graph, nodes, proofs)

    edges = graph["edges"]
    chosen = []
    if mode in ("overview", "search"):
        term = terms[0].casefold() if terms else ""
        matches = [i for i, n in nodes.items() if not term or term in n["name"].casefold()
                   or term in n["module"].casefold() or term == i.casefold()]
        matches.sort(key=lambda i: (nodes[i]["module"], nodes[i]["name"], i))
        selected = set(matches[:size])
        data.update(matches=len(matches), truncated=len(matches) > size)
        if mode == "overview":
            available = [e for e in edges if e["source"] in selected and e["target"] in selected]
            chosen = available[:size]
            data["truncated"] |= len(edges) > len(chosen)
    elif mode in ("callers", "neighbors"):
        focus = select(nodes, terms[0])
        if mode == "callers":
            matches = [e for e in edges if e["kind"] == "calls" and e["target"] == focus]
        else:
            matches = [e for e in edges if focus in (e["source"], e["target"])]
        chosen = matches[:size]
        selected = {focus} | {e[k] for e in chosen for k in ("source", "target")}
        data.update(focus=focus, matches=len(matches), truncated=len(matches) > size)
    else:
        start, end = (select(nodes, term) for term in terms)
        path, chosen, cut = shortest(edges, start, end, size)
        selected = set(path or [start, end])
        data.update(path=path, start=start, end=end, depth=size, max_edge_visits=MAX_VISITS, truncated=cut)
    if mode != "path":
        data["limit"] = size
    unknown = [u for u in graph["unresolved"] if u["source"] in selected]
    data.update(nodes=[nodes[i] for i in sorted(selected)], edges=chosen,
                unresolved=unknown[:size], unresolved_truncated=len(unknown) > size)
    refs = {i for key in ("nodes", "edges", "unresolved") for item in data[key] for i in item["evidence"]}
    data["evidence"] = [proofs[i] for i in sorted(refs)]
    return data


def save(root, output, data):
    folder = store.safe_store(root, output, data["project"]).parent
    exports = folder / "exports"
    version = exports / data["snapshot"]
    try:
        exports.mkdir(mode=0o700, exist_ok=True)
        if link(exports.lstat()) or exports.resolve(strict=True) != exports:
            raise store.StoreError("UNSAFE_OUTPUT")
        version.mkdir(mode=0o700)
        if link(version.lstat()) or version.resolve(strict=True) != version:
            raise store.StoreError("UNSAFE_OUTPUT")
        payload = {k: data[k] for k in ("project", "lane", "snapshot", "profile", "coverage", "graph_hash", "graph")}
        with (version / "graph.json").open("xb") as handle:
            handle.write(store.canonical(dict(schema=1, **payload)) + b"\n")
    except FileExistsError:
        raise store.StoreError("EXPORT_EXISTS") from None
    except OSError:
        raise store.StoreError("EXPORT_FAILED") from None
    data["saved"] = f"exports/{data['snapshot']}/graph.json"


def execute(root, output, requested, options, save_graph, *, action="graph", save_viewer=False):
    try:
        project = store.project_id(root)
        lane, git = git_metadata.current(root)
        manifest, active = load(root, output, project, lane, requested, allow_inventory=action in ("verify", "index"))
        if action == "index":
            from onboarding import reopen
            return reopen(root, output, manifest, active, lane, git)
        if action == "verify":
            from verify import check
            return check(root, manifest, active, lane, git)
        if action in {"architecture", "frontend", "backend", "database", "events", "layers", "flow", "impact", "ask"}:
            terms = [options] if action in ("flow", "impact", "ask") else []
            data = view(manifest, active, action, terms, 0)
            data["current_lane"] = lane
            if save_viewer:
                import viewer
                data["viewer"] = viewer.save(root, output, manifest)
        else:
            data = view(manifest, active, **options)
            if save_graph:
                save(root, output, data)
        return dict(schema=1, operation=action, status="ok", data=data, diagnostics=[])
    except (store.StoreError, sqlite3.Error, OSError) as exc:
        code = baseline.error_code(exc)
    except (TypeError, ValueError, KeyError, IndexError, AttributeError, RecursionError):
        code = "INDEX_CORRUPT"
    return dict(schema=1, operation=action, status="error", data=None,
                diagnostics=[dict(code=code, message=MESSAGES[code])])
