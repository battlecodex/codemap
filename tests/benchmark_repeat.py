"""Serial P7.3 replay of the P7.2 sequence. Windows only for data collection."""
import argparse
from contextlib import closing, contextmanager
from datetime import datetime
import json
from pathlib import Path
import sqlite3
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.path.insert(0, str(HERE))
import benchmark_fixture as fixture
import benchmark_runner as runner

BASE = HERE.parent / "docs/verification/P7.3"
WORKER = HERE / "benchmark_process.py"
METRICS = ("wall_ms", "peak_bytes", "read_bytes", "context_bytes", "parsed", "index_bytes",
           "fact_differences", "ai_calls")


@contextmanager
def measurements():
    """Intercept only the P7.2 runner's process launch. Keep all its assertions and controls."""
    captured = []

    def run(cmd, **kwargs):
        runner.require_equal(cmd[3], str(runner.CLI), "unexpected target")
        p = subprocess.run([*cmd[:3], str(WORKER), *cmd[4:]], **kwargs)
        if p.returncode:
            return p
        marker, peak, reads = p.stderr.strip().split()
        runner.require_equal(marker, b"P73", "counter marker")
        p.stderr = b""
        captured.append(dict(peak_bytes=int(peak), read_bytes=int(reads),
                             context_bytes=len(p.stdout), ai_calls=0))
        return p

    with patch.object(runner, "subprocess", SimpleNamespace(run=run)):
        yield captured


def replay(size, iteration, progress=None):
    with measurements() as costs:
        report = runner.run(size, progress)
    runner.require_equal(len(costs), 13, "missing process counters")
    reference = json.loads((BASE.parent / f"P7.2/shared-{size}.json").read_bytes())
    for row, ref, cost in zip(report["results"], reference["results"], costs[:9], strict=True):
        for key in ("case", "identity", "mode", "parsed", "reused", "affected", "reason",
                    "matches_full", "objects", "graph_objects", "snapshot", "active", "modified", "snapshots"):
            runner.require_equal(row.get(key), ref.get(key), f"reference drift: {key}")
        row.update(cost)
        # Queries use the current database, but don't publish or parse source.
        if "identity" not in row:
            row.update(parsed=0, index_bytes=report["results"][6]["index_bytes"])
        else:
            row["fact_differences"] = 0  # exact manifest/profile/graph match required above
    return dict(size=size, iteration=iteration, finished=datetime.now().astimezone().isoformat(),
                **report)


def growth(count, progress=None):
    rows = []
    with TemporaryDirectory(dir=runner.ROOT, prefix="p73-growth-") as tmp, measurements() as costs:
        root, output = Path(tmp) / "source", Path(tmp) / "data"
        fixture.generate(root, fixture.Spec(100, "shared", 71, "typescript"))
        before = runner.fingerprint(root)
        for i in range(count + 1):
            elapsed, _ = runner.invoke(root, output, "update" if i else "read", before)
            version = f"S{i+1:03d}"
            identity, run, storage = runner.inspect(output, version)
            metrics = run["metrics"]
            runner.validate_mode("noop" if i else "cold", 100, run["actual"], metrics["parsed"],
                                 metrics.get("reused", 0), run["reason"])
            runner.require_equal(run["base"], rows[-1]["snapshot"] if i else None, "previous snapshot")
            if i:
                runner.require_equal(identity, rows[0]["identity"], "payload drift")
            runner.require_equal((storage["objects"], storage["graph_objects"]), (3, 1), "duplicate")
            db_path, = output.glob("*/index.sqlite")
            with closing(sqlite3.connect(db_path.as_uri() + "?mode=ro", uri=True)) as db:
                n, snapshots = db.execute("SELECT count(*),sum(length(metadata)) FROM snapshots").fetchone()
                m, runs = db.execute("SELECT count(*),sum(length(body)) FROM runs").fetchone()
                runner.require_equal((n, m), (i + 1, i + 1), "missing history")
            rows.append(dict(snapshot=version, wall_ms=elapsed, metadata_bytes=snapshots + runs,
                             parsed=metrics["parsed"], identity=identity, **costs[-1], **storage))
            if progress and i % 10 == 0:
                progress(version, snapshots + runs)
    return rows


def distribution(values):
    return dict(min=min(values), median=median(values), max=max(values))


def summarize(reports):
    expected = {(n, i) for n in fixture.SIZES for i in range(1, 6)}
    if len(reports) != len(expected) or {(r["size"], r["iteration"]) for r in reports} != expected:
        raise ValueError("incomplete or duplicate rounds")
    results = {}
    for n in fixture.SIZES:
        runs = [r["results"] for r in reports if r["size"] == n]
        by_case = {}
        for group in zip(*runs, strict=True):
            name = group[0]["case"]
            runner.require_equal({r["case"] for r in group}, {name}, "case drift")
            by_case[name] = {key: distribution([r[key] for r in group])
                             for key in METRICS if key in group[0]}
        results[str(n)] = by_case
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("case", choices=["growth", *map(str, fixture.SIZES)])
    parser.add_argument("--iteration", type=int, choices=range(1, 6))
    args = parser.parse_args()
    if (args.case == "growth") != (args.iteration is None):
        parser.error("specify --iteration only and always for numeric sizes")
    if sys.platform != "win32":
        parser.error("Windows process counters required")

    def progress(label, value):
        print(label, value if value is not None else "", file=sys.stderr, flush=True)

    data = growth(100, progress) if args.case == "growth" else replay(int(args.case), args.iteration, progress)
    print(json.dumps(data, sort_keys=True, separators=(",", ":")))


if __name__ == "__main__":
    main()
