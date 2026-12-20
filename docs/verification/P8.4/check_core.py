"""Compare the public ticket fixture across platforms, with no host application."""
import argparse
from importlib.metadata import version
import json
from pathlib import Path
import platform
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "tests"))
from equivalence import CLI, digest, pair, require, state
from ticket_fixture import ticket_sources


def replay(base):
    source = base / "ticket project Ω"
    history = base / "external data"
    snapshots = []
    for n, (stage, mode, parsed) in enumerate([
        ("A", "full", 5), ("B", "incremental", 2), ("C", "incremental", 3), ("C", "reuse", 0)
    ], 1):
        for name, body in ticket_sources(stage).items():
            path = source / name
            path.parent.mkdir(parents=True, exist_ok=True)
            if not path.exists() or path.read_bytes() != body.encode():
                path.write_bytes(body.encode())
        result = pair(source, history, base / f"fresh-{n}", "structural")
        run = result["run"]
        manifest = result["manifest"]
        require(run["actual"] == mode and run["metrics"]["parsed"] == parsed, "unexpected cache behavior")
        require(manifest["snapshot"] == f"S{n:03d}", "wrong snapshot")
        snapshots.append(dict(stage=stage, snapshot=manifest["snapshot"], parsed=parsed, mode=mode,
                              graph=manifest["graph_hash"], files=manifest["manifest_hash"]))
    require(len({s["graph"] for s in snapshots}) == 3 and snapshots[2]["graph"] == snapshots[3]["graph"],
            "graph did not track changes")

    before = state(source)

    def invoke(action, *flags):
        args = [sys.executable, "-I", "-B", str(CLI), "--root", str(source), "--output", str(history),
                "--request", "-", *flags]
        proc = subprocess.run(args, input=("/read-codebase " + action).encode(), cwd=base,
                              capture_output=True, timeout=60)
        require(not proc.returncode and not proc.stderr and state(source) == before, "failed " + action)
        if "markdown" in flags:
            return proc.stdout.decode()
        result = json.loads(proc.stdout)
        require(result["status"] == "ok", "status " + action)
        return result["data"]

    versions = invoke("history")["versions"]
    require([v["snapshot"] for v in versions] == [s["snapshot"] for s in snapshots], "history")
    require([v["parent"] for v in versions] == [None, "S001", "S002", "S003"], "lineage")
    changes = invoke("diff S001 S003")
    require({f["key"] for f in changes["files"]} ==
            {"service/routes.py", "service/policy.py", "service/events.py", "worker/audit.py"}, "diff")
    deep = invoke("deep", "--save-reports")
    require(deep["manifest"]["snapshot"] == "S005", "deep")
    flow = invoke('flow "Board" --at S005')
    trace, = flow["flows"]
    require(flow["evidence"] and "http_routing_unverified" in trace["gaps"], "flow evidence")
    require(any("emit_audit" in s["label"] for s in trace["steps"]), "event step")
    require(invoke("verify")["freshness"] == "current", "freshness")
    require("S005" in invoke("architecture --at S005", "--format", "markdown"), "text fallback")
    invoke("architecture --at S005", "--save-viewer")
    export = invoke("graph export --at S005", "--save-graph")
    out = history / deep["manifest"]["project"]
    require((out / "reports/S005/INDEX.md").is_file(), "missing report")
    require("default-src 'none'" in (out / "reports/S005/graph.html").read_text(encoding="utf8"), "viewer")
    require((out / "exports/S005/graph.json").is_file(), "missing export")
    require(export["graph"] == deep["graph"] and export["graph_hash"] == digest(deep["graph"]), "graph")
    return dict(structural=snapshots, deep_graph=export["graph_hash"], flow=digest(flow["flows"]),
                diff=digest(changes["files"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--emit", action="store_true", help="Print candidate reference without updating any file")
    args = parser.parse_args()
    require(sys.version_info[:2] == (3, 12), "use Python 3.12 for this matrix")
    for line in (CLI.parent / "requirements-structural.txt").read_text().splitlines():
        name, pinned = line.split("==")
        require(version(name) == pinned, "parser version mismatch for " + name)
    with TemporaryDirectory(dir=ROOT, prefix="P84-") as tmp:
        result = replay(Path(tmp).resolve())
    if args.emit:
        print(json.dumps(result, indent=2, sort_keys=True))
        return
    expected = json.loads((HERE / "expected.json").read_bytes())
    require(expected.keys() == result.keys(), "reference schema")
    for name in expected:
        require(result[name] == expected[name], "cross-platform mismatch in " + name)
    print(json.dumps(dict(system=platform.system(), release=platform.release(), machine=platform.machine(),
                          python=platform.python_version(), sqlite=sqlite3.sqlite_version,
                          fingerprint=digest(result), status="PASS"), sort_keys=True))


if __name__ == "__main__":
    main()
