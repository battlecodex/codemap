"""Check the published single-run data against the P7.1 recipe without running benchmarks."""
import json
import math
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "tests"))
import benchmark_fixture as fixture

ORDER = ("cold", "reread", "noop", "leaf", "percent", "hub", "global", "diff", "show")


def check(report, reference):
    size = reference["size"]
    assert report["schema"] == 1 and report["fixture"] == reference
    assert report["profile"] == "structural" and report["format"] == "markdown"
    rows = report["results"]
    assert tuple(row["case"] for row in rows) == ORDER
    assert all(math.isfinite(r["wall_ms"]) and r["wall_ms"] > 0 for r in rows)

    # Count reachability independently from the saved recipe, including indirect users.
    reached = {0}
    for i, targets in fixture.plan(fixture.Spec(size, "shared", 71, "typescript")):
        if reached.intersection(targets):
            reached.add(i)
    assert rows[5]["affected"] == len(reached) - 1
    assert all(r["affected"] == 0 for r in rows[1:5])
    modes = ["full", "full", "reuse", "incremental", "incremental", "incremental", "full"]
    for i, parsed in enumerate((size, size, 0, 1, size // 100, 1, size)):
        row = rows[i]
        assert row["snapshot"] == f"S{i+1:03d}"
        assert row["mode"] == modes[i] and row["parsed"] == parsed and row["reused"] == size - parsed
        assert row["reason"] == ("GLOBAL_CHANGE" if i == 6 else None)
        assert row["matches_full"] == (True if i else None)
        assert row["core_ms"] >= 0 and row["index_bytes"] > 0
        assert row["graph_objects"] == max(1, i - 1)
        assert row["objects"] == (3, 3, 3, 5, 7, 9, 12)[i]
        assert all(re.fullmatch("[a-f0-9]{64}", h) for h in row["identity"].values())
    for key in ("graph_hash", "manifest_hash", "config_hash"):
        hashes = [r["identity"][key] for r in rows[:7]]
        assert hashes[0] == hashes[1] == hashes[2]
        if key == "config_hash":
            assert len(set(hashes[:6])) == 1 and hashes[6] != hashes[0]
        else:
            assert len(set(hashes)) == 5
    assert rows[7]["snapshots"] == ["S001", "S006"] and rows[7]["modified"] == size // 100 + 2
    assert (rows[8]["snapshot"], rows[8]["active"]) == ("S001", "S007")


def check_context(reports):
    env = json.loads((HERE / "environment.json").read_bytes())
    runtime, protocol = env["runtime"], env["protocol"]
    system = reports[0]["environment"]
    assert runtime["python"].split()[0] == system["python"]
    assert runtime["sqlite"] == system["sqlite"]
    assert all(runtime[k] == v for k, v in system["parsers"].items())
    assert env["host"]["logical_processors"] == system["cpu_threads"]
    assert protocol["sizes"] == [r["fixture"]["size"] for r in reports]
    assert protocol["sample_count_per_size"] == 1
    for report in reports:
        for field in ("seed", "language", "shape"):
            assert protocol[field] == report["fixture"][field]
        assert protocol["profile"] == report["profile"] and protocol["output"] == report["format"]

    replay = json.loads((HERE / "stages.json").read_bytes())
    assert replay["fixture"] == reports[1]["fixture"]
    rows = replay["results"]
    assert [r["case"] for r in rows] == ["cold", "noop", "leaf"]
    assert [r["parsed"] for r in rows] == [1000, 0, 1]
    for row in rows:
        stages = row["exclusive_ms"]
        assert row["calls"]["inventory"] == 2 and row["calls"]["syntax"] == 1000
        assert set(stages) == set(row["calls"]) | {"other"}
        assert all(math.isfinite(v) and v >= 0 for v in stages.values())
        assert abs(sum(stages.values()) - row["main_ms"]) < 0.01


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions")
    matrix = json.loads((HERE.parent / "P7.1/matrix.json").read_bytes())
    reports = []
    for size in fixture.SIZES:
        report = json.loads((HERE / f"shared-{size}.json").read_bytes())
        ref, = [r for r in matrix if (r["size"], r["language"], r["shape"]) == (size, "typescript", "shared")]
        check(report, ref)
        reports.append(report)
        assert report["environment"] == reports[0]["environment"]
        print("PASS", size, "files,", len(report["results"]), "scenarios")
    check_context(reports)
    print("PASS environment and diagnostic replay")
    for i, name in enumerate(ORDER):
        print(name, *[f"{r['results'][i]['wall_ms'] / 1000:.3f}" for r in reports])
