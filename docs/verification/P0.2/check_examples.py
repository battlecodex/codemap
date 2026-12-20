"""Check only the synthetic Markdown examples. No scanner or target access."""
from hashlib import sha256
import json
from pathlib import Path, PureWindowsPath
import re
from time import perf_counter

start = perf_counter()
docs = Path(__file__).resolve().parents[2]
if not __debug__:
    raise SystemExit("Run without -O to enable assertions")


def examples(text):
    return [json.loads(block) for block in re.findall(r"```json\n(.*?)\n```", text, re.S)]


def digest(obj):
    data = json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return sha256(data.encode()).hexdigest()


contract = (docs / "contracts.md").read_text(encoding="utf-8")
fixtures = (docs / "fixtures.md").read_text(encoding="utf-8")
responses, runs, manifest, graph, diff, change, bad = examples(contract)
sequence, = examples(fixtures)
source = contract.split("```python\n")[1].split("```")[0]
file, = manifest["files"]
assert file["hash"] == sha256(source.encode()).hexdigest()
assert manifest["config_hash"] == digest(manifest["profile"])
assert manifest["graph_hash"] == digest(graph)
coverage = manifest["coverage"]
assert coverage["found"] == coverage["eligible"] + sum(coverage["skipped"].values())
assert coverage["eligible"] == len(manifest["files"]) == coverage["parsed"] + coverage["failed"]
assert change["before"]["field"] == "items" and change["after"]["field"] == "results"
for msg in responses:
    assert msg["schema"] == 1
    assert (msg["status"] == "error") == (msg["data"] is None and bool(msg["diagnostics"]))

nodes = {n["id"] for n in graph["nodes"]}
proof = {e["id"] for e in graph["evidence"]}
versions = {r["snapshot"] for r in runs if r["snapshot"]}


def diagnose(kind, item):
    """Small checks for example M, not a general schema validator."""
    if kind == "run":
        publish = item["status"] == "ok" and item["requested"] != "quick"
        if publish != bool(item["snapshot"]) or item["active"] != (item["snapshot"] or item["base"]):
            return "RUN_PUBLICATION"
    if kind == "manifest":
        if item["parent"] == item["snapshot"]:
            return "PARENT_CYCLE"
        if digest(item["files"]) != item["manifest_hash"]:
            return "HASH_MISMATCH"
    if kind in ("node", "edge"):
        if not item["evidence"] or not set(item["evidence"]) <= proof:
            return "MISSING_EVIDENCE"
    if kind == "edge":
        if not {item["source"], item["target"]} <= nodes:
            return "DANGLING_EDGE"
        if item["status"] == "RUNTIME_VERIFIED" and not item.get("runtime"):
            return "RUNTIME_PROOF_REQUIRED"
    if kind == "evidence":
        path = item["path"]
        if PureWindowsPath(path).anchor or "\\" in path or set(path.split("/")) & {"", ".", ".."}:
            return "UNSAFE_PATH"
        if (item["path"], item["hash"]) != (file["path"], file["hash"]):
            return "HASH_MISMATCH"
        lo, hi = item["lines"]
        if not 1 <= lo <= hi <= len(source.splitlines()):
            return "BAD_RANGE"
    if kind == "diff":
        if not {item["from"], item["to"]} <= versions:
            return "SNAPSHOT_NOT_FOUND"
        if item["compatibility"] == "limited" and not item["reasons"]:
            return "REASON_REQUIRED"


groups = dict(run=runs, manifest=[manifest], node=graph["nodes"], edge=graph["edges"],
              evidence=graph["evidence"], diff=[diff])
for kind, records in groups.items():
    for record in records:
        assert diagnose(kind, record) is None, (kind, record)
assert {case["object"] for case in bad} == set(groups)
for case in bad:
    kind = case["object"]
    original = groups[kind][0]
    assert case["field"] in original
    mutated = {**original, case["field"]: case["value"]}
    assert diagnose(kind, mutated) == case["expect"], case

active = None
for r in runs:
    assert r["base"] == active
    if r["status"] != "ok":
        assert r["reason"] and not r["snapshot"]
    if r["actual"] == "reuse":
        assert r["metrics"]["parsed"] == 0
    active = r["active"]
assert active == "S003" and versions == {"S001", "S002", "S003"}
assert (manifest["run"], manifest["snapshot"]) == (runs[0]["run"], runs[0]["snapshot"])
assert all(diff[key] == [] for key in ("files", "structure", "contracts", "flows", "evidence_changes", "impact"))

assert [row["actual"] for row in sequence] == ["full", "incremental", "full", "reuse"]
assert [row["input"] for row in sequence] == list("ABCC")
paths = {"web/Board.tsx", "web/client.ts", "service/app.py", "service/routes.py", "service/store.py"}
for i, row in enumerate(sequence, 1):
    assert row["case"] == f"H{i:02}" and row["snapshot"] == f"S{i:03}"
    assert row["parent"] == (f"S{i-1:03}" if i > 1 else None)
    assert set(row["modified"]) <= paths and not paths.intersection(row["added"])
    paths.update(row["added"])
    assert len(paths) == row["files"]
assert len(paths) == 8 and not sequence[-1]["modified"]
roadmap = (docs.parent / "ROADMAP.md").read_text(encoding="utf-8")
cases = {f"H{i:02}" for i in range(1, 13)}
assert set(re.findall(r"^\| (H\d+) ", roadmap, re.M)) == cases
assert {row["case"] for row in sequence} | set(re.findall(r"^\| (H\d+) ", fixtures, re.M)) == cases
print(f"PASS: 8 JSON blocks, 4 hashes, {len(runs)} runs, {len(bad)} negative cases")
print(f"PASS: A/B/C/C chain and H01-H12 mapping ({(perf_counter()-start)*1000:.2f} ms total)")
