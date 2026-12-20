"""Directed comparisons of verified endpoints. No database or source access."""
from collections import defaultdict, deque
import changes
import snapshot_store as store


def facts(graph):
    for node in graph["nodes"]:
        yield ("nodes", node["id"]), node
    for edge in graph["edges"]:
        yield ("edges", edge["source"], edge["kind"], edge["target"]), edge


def graph_changes(old, new, *, details=False):
    """Separate stable facts from the locations and hashes backing them."""
    summary = dict(nodes=dict(added=0, removed=0, modified=0),
                   edges=dict(added=0, removed=0, modified=0), evidence_changes=0)
    structure, evidence = [], []
    before, after = dict(facts(old)), dict(facts(new))
    if details:
        nodes = {n["id"]: n for g in (old, new) for n in g["nodes"]}
        proofs = {e["id"]: e for g in (old, new) for e in g["evidence"]}
    for key in sorted(before.keys() | after.keys()):
        left, right = before.get(key), after.get(key)
        if left == right:
            continue
        kind = "added" if left is None else "removed" if right is None else "modified"
        proof_only = (left is not None and right is not None and
                      {k: v for k, v in left.items() if k != "evidence"} ==
                      {k: v for k, v in right.items() if k != "evidence"})
        if proof_only:
            summary["evidence_changes"] += 1
        else:
            summary[key[0]][kind] += 1
        if details:
            item = dict(key=":".join(key), entity=key[0], kind=kind, before=left, after=right)
            if key[0] == "edges":
                src, dst = nodes[key[1]], nodes[key[3]]
                item.update(source_module=src["module"], target_module=dst["module"],
                            source_name=src["name"], target_name=dst["name"])
            else:
                item["line"] = proofs[(right or left)["evidence"][0]]["lines"][0]
            (evidence if proof_only else structure).append(item)
    return summary, structure, evidence


def file_items(old, new, overlap_only, limits):
    left = {f["path"]: f["hash"] for f in old["files"]}
    right = {f["path"]: f["hash"] for f in new["files"]}
    if overlap_only:
        shared = left.keys() & right.keys()
        if not shared:
            raise store.StoreError("INCOMPATIBLE_SNAPSHOT")
        left = {p: left[p] for p in shared}
        right = {p: right[p] for p in shared}
        limits.append("Only paths inventoried on both sides are compared. Additions and removals are unknown.")
    _, delta = changes.compare_files(left, right)
    if delta["ambiguous"]:
        limits.append("Duplicate content. Ambiguous moves remain additions and removals.")
    result = []
    for kind in ("added", "removed", "modified"):
        for p in delta[kind]:
            result.append(dict(kind=kind, key=p,
                               before=dict(path=p, hash=left[p]) if p in left else None,
                               after=dict(path=p, hash=right[p]) if p in right else None))
    for pair in delta["renamed"]:
        a, b = pair["before"], pair["after"]
        result.append(dict(kind="renamed", key=a, before=dict(path=a, hash=left[a]),
                           after=dict(path=b, hash=right[b])))
    return sorted(result, key=lambda item: item["key"])


def paths(graph, changed):
    """Build a shortest-path tree within ONE version, without stitching lanes."""
    modules = {n["id"]: n["module"] for n in graph["nodes"]}
    reverse = defaultdict(dict)
    for group in ("edges", "imports", "exports"):
        for link in graph.get(group, ()):
            if link.get("kind") == "declares":
                continue
            src = modules[link["source"]]
            for field in ("module_id", "target"):
                if field in link:
                    dst = modules[link[field]]
                    if src != dst:
                        reverse[dst].setdefault(src, link["evidence"])
    pending = deque(sorted(changed & reverse.keys()))
    tree = {}
    while pending:
        target = pending.popleft()
        distance = tree[target][0] + 1 if target in tree else 1
        for source in sorted(reverse[target]):
            if source not in changed and source not in tree:
                tree[source] = distance, target, reverse[target][source]
                pending.append(source)
    return tree


def impact(old, new, files, limits):
    changed = {f[k]["path"] for f in files for k in ("before", "after") if f[k]}
    if not changed:
        return []
    candidates = {}
    for version in (new, old):
        tree = paths(version["graph"], changed)
        for module, (distance, _, _) in tree.items():
            if module not in candidates or distance < candidates[module][0]:
                candidates[module] = distance, version["snapshot"], tree
    # Bound repeated paths in large fan-outs. Keep the complete file and fact diffs.
    result = []
    for module in sorted(candidates, key=lambda m: (candidates[m][0], m))[:100]:
        distance, snapshot, tree = candidates[module]
        chain, evidence = [module], set()
        while chain[-1] in tree:
            _, target, refs = tree[chain[-1]]
            chain.append(target)
            evidence.update(refs)
        result.append(dict(module=module, distance=distance, snapshot=snapshot, path=chain,
                           evidence=sorted(evidence), status="INFERRED"))
    if len(candidates) > len(result):
        limits.append(f"Showing the nearest 100 of {len(candidates)} dependent modules.")
    return result


def reasons(left, right):
    result = []
    if left["scope"] != right["scope"]:
        result.append("SCOPE_CHANGED")
    if left["depth"] != right["depth"]:
        result.append("DEPTH_CHANGED")
    if left["parser"] != right["parser"] or left["python"] != right["python"]:
        result.append("PARSER_CHANGED")
    if left["resolver"] != right["resolver"]:
        result.append("RESOLVER_CHANGED")
    return result or (["PROFILE_CHANGED"] if left != right else [])


def compare(old, new):
    if old["project"] != new["project"]:
        raise store.StoreError("PROJECT_MISMATCH")
    why = reasons(old["profile"], new["profile"])
    limits = ["Application contracts and runtime flows are not extracted by this version."]
    files = file_items(old, new, "SCOPE_CHANGED" in why, limits)
    data = dict(schema=1, project=old["project"], to=new["snapshot"], from_lane=old["lane"],
                to_lane=new["lane"], compatibility="limited" if why else "full", reasons=why,
                files=files, architecture=None, structure=None, contracts=None, flows=None,
                evidence_changes=None, impact=None, limits=limits)
    data["from"] = old["snapshot"]
    if why:
        limits.append("Analysis profiles differ. Structural comparisons and impact are unavailable.")
    elif old["profile"]["depth"] in ("structural", "deep"):
        summary, structure, evidence = graph_changes(old["graph"], new["graph"], details=True)
        data.update(architecture=summary, structure=structure, evidence_changes=evidence,
                    impact=impact(old, new, files, limits))
        limits.append("Impact follows static dependency paths only. Unresolved links can hide consumers.")
    else:
        limits.append("Inventory snapshots contain file facts only.")
    return data
