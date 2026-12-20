"""Compare complete inventories and trace candidates in both resolved graphs."""
from collections import Counter, defaultdict, deque


def fallback(previous, profile):
    if previous is None:
        return "NO_BASELINE"
    old = previous["profile"]
    if old == profile:
        return None
    # A tsconfig change can redirect even byte-identical consumers.
    if (old["depth"] == profile["depth"] in ("structural", "deep")
            and old["scope"] == profile["scope"]
            and isinstance(old["resolver"], dict)
            and old["resolver"].get("configs") != profile["resolver"]["configs"]):
        return "GLOBAL_CHANGE"
    return "PROFILE_CHANGED"


def compare_files(old, new):
    """Match equal bytes only if unique across BOTH whole inventories."""
    removed = old.keys() - new.keys()
    added = new.keys() - old.keys()
    modified = sorted(p for p in old.keys() & new.keys() if old[p] != new[p])
    counts = dict(added=len(added), removed=len(removed), modified=len(modified))
    renamed, ambiguous = [], []
    if added and removed:
        before, after = Counter(old.values()), Counter(new.values())
        sources, targets = defaultdict(list), defaultdict(list)
        for path in sorted(removed):
            sources[old[path]].append(path)
        for path in sorted(added):
            targets[new[path]].append(path)
        for key, paths in sources.items():
            if key not in targets:
                continue
            if before[key] == after[key] == 1:
                src, dst = paths[0], targets[key][0]
                removed.remove(src)
                added.remove(dst)
                renamed.append(dict(before=src, after=dst))
            else:
                ambiguous.append(dict(removed=paths, added=targets[key]))
    return counts, dict(added=sorted(added), removed=sorted(removed), modified=modified,
                        renamed=renamed, ambiguous=ambiguous, affected=None)


def dependencies(graph, reverse):
    modules = {n["id"]: n["module"] for n in graph["nodes"]}
    outcomes = defaultdict(set)
    for group in ("edges", "imports", "exports", "unresolved"):
        for item in graph.get(group, ()):
            if item.get("kind") == "declares":
                continue
            source = modules[item["source"]]
            # Immediate modules matter even on missing symbols and barrel exports.
            for key in ("module_id", "target"):
                if key in item:
                    target = modules[item[key]]
                    if target != source:
                        reverse[target].add(source)
            outcomes[source].add((group, item["source"], item.get("kind"), item.get("module_id"),
                                  item.get("target"), item.get("unresolved_reason"), item.get("reason"),
                                  tuple(item["evidence"])))
    return outcomes


def affected(old, new, changed):
    """Iterative reverse closure including bindings which gained or lost a target."""
    if not changed:
        return []
    reverse = defaultdict(set)
    before = dependencies(old, reverse)
    after = dependencies(new, reverse)
    visited = set(changed)
    visited.update(p for p in before.keys() | after.keys() if before.get(p) != after.get(p))
    return consumers(reverse, visited, changed)


def consumers(reverse, visited, changed):
    """Return unchanged modules reachable from the seeds in the reverse graph."""
    queue = deque(visited)
    while queue:
        for path in reverse.get(queue.popleft(), ()):
            if path not in visited:
                visited.add(path)
                queue.append(path)
    return sorted(visited - changed)


def summarize(previous, current, graph):
    if not previous:
        return "baseline", None, None
    if current["config_hash"] != previous["config_hash"]:
        return "profile_changed", None, None
    old = {f["path"]: f["hash"] for f in previous["files"]}
    new = {f["path"]: f["hash"] for f in current["files"]}
    counts, delta = compare_files(old, new)
    if current["profile"]["depth"] in ("structural", "deep"):
        changed = (old.keys() ^ new.keys()) | set(delta["modified"])
        delta["affected"] = affected(previous["graph"], graph, changed)
    return ("changed" if any(counts.values()) else "unchanged"), counts, delta
