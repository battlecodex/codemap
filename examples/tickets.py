"""Replay three synthetic ticket snapshots with the real CLI and pinned parsers."""
import argparse
from importlib.metadata import PackageNotFoundError, version
import json
import os
from pathlib import Path
import platform
import sqlite3
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory, mkdtemp
from time import perf_counter_ns

ROOT = Path(__file__).resolve().parents[1]
VERIFY = ROOT / "docs/verification"
sys.path.insert(0, str(ROOT / "tests"))
from equivalence import CLI, digest, require, state
from ticket_fixture import ticket_sources


def replay(base, expected):
    source, output = base / "tickets", base / "data"

    def request(action, *options):
        before = state(source)
        command = [sys.executable, "-I", "-B", str(CLI), "--root", str(source), "--output", str(output),
                   "--request", "/read-codebase " + action, *options]
        start = perf_counter_ns()
        process = subprocess.run(command, capture_output=True, cwd=base, timeout=60)
        elapsed = round((perf_counter_ns() - start) / 1_000_000, 3)
        require(state(source) == before, "fixture modified by " + action)
        require(process.returncode == 0 and not process.stderr, f"{action} exit {process.returncode}")
        if "markdown" in options:
            return process.stdout.decode("utf8").replace(project, "P-tickets")
        result = json.loads(process.stdout)
        require(result["status"] == "ok", action)
        return result["data"], elapsed

    samples = {}
    for stage, reference in zip("ABC", expected["structural"][:3], strict=True):
        for name, body in ticket_sources(stage).items():
            path = source / name
            path.parent.mkdir(parents=True, exist_ok=True)
            if not path.exists() or path.read_bytes() != body.encode():
                path.write_bytes(body.encode())
        data, elapsed = request("read", "--profile", "structural") if stage == "A" else request("update")
        manifest, run = data["manifest"], data["run"]
        project = manifest["project"]
        actual = dict(stage=stage, snapshot=manifest["snapshot"], mode=run["actual"],
                      parsed=run["metrics"]["parsed"], graph=digest(data["graph"]), files=digest(manifest["files"]))
        require(actual == reference and manifest["graph_hash"] == actual["graph"]
                and manifest["manifest_hash"] == actual["files"], "P8.4 mismatch at " + stage)
        reused = run["metrics"]["reused"]
        require(reused + actual["parsed"] == len(ticket_sources(stage)), "cache count at " + stage)
        samples[stage] = dict(wall_ms=elapsed, parsed=actual["parsed"], reused=reused)

    history, _ = request("history")
    versions = [(v["snapshot"], v["parent"]) for v in history["versions"]]
    require(versions == [("S001", None), ("S002", "S001"), ("S003", "S002")], "snapshot lineage")
    reports = {}
    for snapshot in ("S001", "S002", "S003"):
        reports[snapshot + ".md"] = request("architecture --at " + snapshot, "--format", "markdown")
    for pair, files in [
        ("S001 S002", ["service/policy.py"]),
        ("S002 S003", ["service/events.py", "worker/audit.py"]),
        ("S001 S003", ["service/policy.py", "service/events.py", "worker/audit.py"]),
    ]:
        action = "diff " + pair
        delta, _ = request(action, "--save-viewer")
        changes = sorted((item["kind"], item["key"]) for item in delta["files"])
        require(changes == sorted([("added", name) for name in files] + [("modified", "service/routes.py")]),
                "wrong file changes for " + pair)
        reports[pair.replace(" ", "-") + ".md"] = request(action, "--format", "markdown")
        viewer = output / project / delta["viewer"]
        require(viewer.is_file(), "missing viewer for " + pair)
        if pair == "S001 S003":
            require(digest(delta["files"]) == expected["diff"], "P8.4 endpoint diff")
            reports["graph.html"] = viewer.read_text(encoding="utf8").replace(project, "P-tickets")
    reports["flow.md"] = request('flow "Board" --at S003', "--format", "markdown")
    for name, body in reports.items():
        (base / name).write_bytes(body.encode("utf8"))
    return samples, reports


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=int, default=1, metavar="N", help="independent histories (default 1)")
    parser.add_argument("--check", action="store_true", help="compare published examples and remove temporary data")
    args = parser.parse_args()
    if args.runs < 1:
        parser.error("--runs must be positive")
    if sys.version_info[:2] != (3, 12):
        parser.error("use Python 3.12 with the structural requirements")
    packages = {}
    for line in (CLI.parent / "requirements-structural.txt").read_text().splitlines():
        name, pin = line.split("==")
        try:
            packages[name] = version(name)
        except PackageNotFoundError:
            parser.error(f"missing {name}, install skills/read-codebase/scripts/requirements-structural.txt")
        require(packages[name] == pin, "check parser version for " + name)
    expected = json.loads((VERIFY / "P8.4/expected.json").read_bytes())
    rows = []
    with TemporaryDirectory(dir=ROOT, prefix="P92-test-") as tmp:
        for n in range(args.runs):
            if n == 0 and not args.check:
                demo = Path(mkdtemp(dir=ROOT, prefix="P92-tickets-"))
                print("Demo", demo.as_uri(), flush=True)
                base = demo
            else:
                base = Path(tmp) / str(n)
            sample, reports = replay(base, expected)
            if n == 0:
                first = reports
                if args.check:
                    for name, text in reports.items():
                        folder = {"graph.html": "P4.3/example", "S001.md": "P4.1/example",
                                  "S003.md": "P4.1/example"}.get(name, "P9.2")
                        reference = (VERIFY / folder / name).read_text(encoding="utf8")
                        if name == "graph.html":
                            # The public P4.3 pair was exported on Windows with Python 3.12.10.
                            # Adapt only its two profile fields. Keep the actual HTML intact.
                            for field, value in [('"python":[3,12,10]', f'"python":[3,12,{sys.version_info.micro}]'),
                                                 ('"ignore_case":true', '"ignore_case":' + json.dumps(os.name == "nt"))]:
                                require(reference.count(field) == 2, "unexpected viewer profile")
                                reference = reference.replace(field, value)
                        require(text == reference, "drift in " + name)
            else:
                require(first == reports, "reports differ across runs")
            rows.append(sample)
    result = dict(system=platform.system(), machine=platform.machine(), python=platform.python_version(),
                  sqlite=sqlite3.sqlite_version, parsers=packages, runs=rows,
                  median_wall_ms={stage: median(row[stage]["wall_ms"] for row in rows) for stage in "ABC"})
    if args.check:
        print(json.dumps(result, indent=2))
    else:
        (demo / "benchmark.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf8")
        print("S001 -> S002 -> S003", (demo / "graph.html").as_uri())
        print("Median wall time (ms)", result["median_wall_ms"])


if __name__ == "__main__":
    main()
