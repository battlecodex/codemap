"""Fixture-only comparison. No project lookup, database, import or execution of graph data."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from generate import SOURCES, hashes

RELATIONS = {"contains": "declares", "imports": "imports", "re_exports": "reexports", "calls": "calls"}
VERSION = "0.9.131"


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def parse(raw):
    def distinct(items):
        obj = dict(items)
        require(len(obj) == len(items), "duplicate_key")
        return obj

    def invalid_constant(_):
        raise ValueError("nonfinite")

    return json.loads(raw, object_pairs_hook=distinct, parse_constant=invalid_constant)


def digest(obj):
    return sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False, allow_nan=False,
                             separators=(",", ":")).encode()).hexdigest()


def load_examples(mode):
    require(mode in ("directed", "default"), "bad_sample")
    local = parse((HERE.parents[2] / "docs/verification/P2.3/example/graph.json").read_bytes())
    external = parse((HERE / "example" / f"graphify-{mode}.json").read_bytes())
    return local, external


def location(record):
    # Only the exact five known fixture paths, never paths supplied to open().
    path, label = record.get("source_file"), record.get("source_location")
    require(isinstance(path, str) and path in SOURCES, "unknown_source")
    require(isinstance(label, str) and re.fullmatch(r"L[1-9][0-9]{0,5}", label), "bad_line")
    line = int(label[1:])
    require(line <= len(SOURCES[path].splitlines()), "outside_source")
    return path, line


def confidence(item):
    require(item.get("confidence") in ("EXTRACTED", "INFERRED"), "unknown_confidence")
    score = item.get("confidence_score")
    require(type(score) in (int, float) and 0 <= score <= 1, "bad_score")
    return item["confidence"]


def reference(local):
    graph = local["graph"]
    require(local["schema"] == 1 and digest(graph) == local["graph_hash"], "bad_local_hash")
    expected = hashes()
    proofs = {p["id"]: p for p in graph["evidence"]}
    require(all(expected.get(p["path"]) == p["hash"] for p in proofs.values()), "source_changed")
    symbols = {}
    for node in graph["nodes"]:
        path = node["module"]
        label = path.split("/")[-1] if node["kind"] == "module" else node["name"] + "()"
        line = proofs[node["evidence"][0]]["lines"][0]
        key = path, line, label
        require(key not in symbols, "ambiguous_local_symbol")
        symbols[key] = node["id"]
    edges = {(e["source"], e["kind"], e["target"]): e for e in graph["edges"]}
    return symbols, edges, proofs


def compare(local, external):
    meta = external.get("graph")
    require(isinstance(meta, dict) and type(meta.get("schema_version")) is int
            and meta["schema_version"] == 1, "unsupported_schema")
    require(meta.get("graphify_version") == VERSION, "unsupported_producer")
    require(type(external.get("directed")) is bool and external.get("multigraph") is False
            and external.get("hyperedges") == [], "unsupported_graph")
    require(isinstance(external.get("nodes"), list) and isinstance(external.get("links"), list),
            "bad_collections")
    symbols, edges, proofs = reference(local)
    ids, mapped = {}, set()
    for node in external["nodes"]:
        require(isinstance(node, dict) and node.get("_origin") == "ast"
                and node.get("file_type") == "code", "bad_node_origin")
        key = node.get("id")
        require(isinstance(key, str) and key and key not in ids, "bad_node_id")
        require(isinstance(node.get("label"), str), "bad_label")
        candidate = symbols.get((*location(node), node["label"]))
        require(candidate and candidate not in mapped, "unmatched_or_duplicate_node")
        ids[key] = candidate
        mapped.add(candidate)

    rows, seen = [], set()
    matched, held = Counter(), Counter()
    directed = external["directed"]
    for link in external["links"]:
        require(isinstance(link, dict) and link.get("_origin") == "ast", "bad_link_origin")
        path, line = location(link)
        original = confidence(link)
        other = link.get("also_seen", [])
        require(isinstance(other, list), "bad_observations")
        for obs in other:
            require(isinstance(obs, dict) and location(obs) == (path, line)
                    and confidence(obs) == original, "conflicting_observation")
        src, dst, kind = link.get("source"), link.get("target"), link.get("relation")
        require(isinstance(src, str) and isinstance(dst, str) and src in ids and dst in ids, "dangling_link")
        require(isinstance(kind, str) and kind, "bad_relation")
        triple = ids[src], RELATIONS.get(kind), ids[dst]
        edge = edges.get(triple) if directed else None
        reason = "undirected" if not directed else "no_local_relation"
        if edge:
            reason = "location_mismatch"
            if any(p["path"] == path and p["lines"][0] == line
                   and (kind != "calls" or p.get("role") == "call")
                   for p in (proofs[key] for key in edge["evidence"])):
                reason = "duplicate" if triple in seen else None
        row = dict(source=src, target=dst, relation=kind, path=path, line=line,
                   confidence=original, score=link["confidence_score"], origin="graphify.ast")
        if reason:
            held[kind] += 1
            row.update(external_status="UNKNOWN", reason=reason)
        else:
            seen.add(triple)
            matched[triple[1]] += 1
            row.update(external_status="INFERRED", local_status=edge["status"], local_kind=triple[1])
        rows.append(row)

    # Local hashes authenticate the reference only. Matching locations cannot
    # establish that another tool analyzed identical source bytes.
    blockers = ["no_source_hashes", "no_snapshot_binding"]
    if not directed:
        blockers.append("undirected")
    if held:
        blockers.append("unmapped_links")
    return dict(producer=VERSION, schema=1, directed=directed, artifact_digest=digest(external),
                project=local["project"], snapshot=local["snapshot"], graph_hash=local["graph_hash"],
                mapped_nodes=len(mapped), matched=dict(matched), held=dict(held), links=rows,
                decision="DEFER", blockers=blockers, imported=0)


if __name__ == "__main__":
    print(json.dumps({mode: compare(*load_examples(mode)) for mode in ("default", "directed")},
                     ensure_ascii=True, sort_keys=True, indent=2))
