"""Validate all saved P7.3 samples offline. Write the aggregate only when requested."""
import argparse
import json
import math
from pathlib import Path
import runpy
import sys

HERE = Path(__file__).resolve().parent
PREVIOUS = HERE.parent / "P7.2"
sys.path.insert(0, str(HERE.parents[2] / "tests"))
import benchmark_repeat as repeat

check_timeline = runpy.run_path(str(PREVIOUS / "check_results.py"))["check"]


def read(path):
    return json.loads(path.read_bytes())


def counters(row):
    for key in ("read_bytes", "peak_bytes", "context_bytes", "index_bytes"):
        assert type(row[key]) is int and row[key] > 0, key
    assert row["ai_calls"] == 0
    assert math.isfinite(row["wall_ms"]) and row["wall_ms"] > 0


def validate_round(report, size, iteration, reference):
    assert report["size"] == size and report["iteration"] == iteration
    check_timeline(report, reference["fixture"])
    for i, (row, ref) in enumerate(zip(report["results"], reference["results"], strict=True)):
        counters(row)
        if i < 7:
            assert row["identity"] == ref["identity"] and row["fact_differences"] == 0
        else:
            assert row["parsed"] == 0 and row["index_bytes"] == report["results"][6]["index_bytes"]
            assert "fact_differences" not in row


def validate_growth(rows, identity):
    assert len(rows) == 101
    previous = 0
    for i, row in enumerate(rows):
        counters(row)
        assert row["snapshot"] == f"S{i+1:03d}"
        assert row["objects"] == 3 and row["graph_objects"] == 1
        assert row["identity"] == identity and row["parsed"] == (0 if i else 100)
        assert row["metadata_bytes"] > previous
        previous = row["metadata_bytes"]
    return dict(updates=100, metadata_delta=rows[-1]["metadata_bytes"] - rows[0]["metadata_bytes"],
                index_delta=rows[-1]["index_bytes"] - rows[0]["index_bytes"],
                wall_ms=repeat.distribution([r["wall_ms"] for r in rows[1:]]))


def validate_profile(data, fixture):
    assert data["fixture"] == fixture
    assert [r["case"] for r in data["results"]] == ["cold", "noop", "leaf"]
    assert [r["parsed"] for r in data["results"]] == [10000, 0, 1]
    fractions = {}
    for row in data["results"]:
        calls, ms = row["calls"], row["exclusive_ms"]
        assert calls["inventory"] == 2 and calls["syntax"] == 10000
        assert calls["file_read"] == 20000 and calls["path_check"] >= 20000
        assert set(ms) == set(calls) | {"other"}
        assert all(math.isfinite(t) and t >= 0 for t in ms.values())
        assert abs(sum(ms.values()) - row["main_ms"]) < 0.01
        elapsed = sum(ms[k] for k in ("inventory", "file_read", "path_check"))
        fractions[row["case"]] = round(elapsed / row["main_ms"], 6)
    return fractions


def aggregate():
    reports = []
    for n in repeat.fixture.SIZES:
        reference = read(PREVIOUS / f"shared-{n}.json")
        for i in range(1, 6):
            report = read(HERE / f"shared-{n}-{i}.json")
            validate_round(report, n, i, reference)
            reports.append(report)
    by_size = repeat.summarize(reports)
    ratio = by_size["10000"]["leaf"]["wall_ms"]["median"] / by_size["10000"]["cold"]["wall_ms"]["median"]
    growth = validate_growth(read(HERE / "shared-growth-1.json"), reports[0]["results"][0]["identity"])
    fractions = validate_profile(read(HERE / "stages.json"), reports[-1]["fixture"])
    return dict(schema=1, samples=135, rounds_per_size=5, independent_controls=60,
                sizes=by_size, growth=growth, inventory_fraction=fractions,
                leaf_over_cold=round(ratio, 6), target_met=ratio < 0.5)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save", action="store_true")
    result = parser.parse_args()
    summary = aggregate()
    path = HERE / "summary.json"
    if result.save:
        with path.open("x", encoding="utf8") as out:
            json.dump(summary, out, sort_keys=True, indent=2)
            out.write("\n")
    assert read(path) == summary
    print("PASS 135 samples, 60 controls, 100 no-ops, 3 profiles")
    print(json.dumps({k: v for k, v in summary.items() if k != "sizes"}))
