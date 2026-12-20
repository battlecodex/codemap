"""Rehearse a v1 rollback with disposable indexes and an unchanged source root."""
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tests"))
from equivalence import CLI, require, state


def hashes(folder):
    return {p.relative_to(folder): sha256(p.read_bytes()).hexdigest()
            for p in folder.rglob("*") if p.is_file()}


def check(base):
    root = base / "source"
    root.mkdir()
    sample = root / "shop.py"
    sample.write_bytes(b"def price(): return 42\n")
    original, backup, trial, restored = (base / name for name in ("original", "backup", "trial", "restored"))

    def invoke(output, action, *options, error=None):
        before = state(root)
        cmd = [sys.executable, "-I", "-B", "-S", str(CLI), "--root", str(root), "--output", str(output),
               "--request", "/read-codebase " + action, *options]
        proc = subprocess.run(cmd, cwd=base, capture_output=True, timeout=60)
        require(before == state(root), "source changed during " + action)
        require(proc.returncode == int(error is not None) and not proc.stderr, "exit " + action)
        result = json.loads(proc.stdout)
        require(result["schema"] == 1 and result["status"] == ("error" if error else "ok"), action)
        if error:
            require(result["diagnostics"][0]["code"] == error, action + " should report " + error)
        return result["data"]

    initial = invoke(original, "read", "--profile", "structural", "--save-reports")
    project = initial["manifest"]["project"]
    sample.write_bytes(b"def price(): return 17\n")
    invoke(original, "update")
    invoke(original, "graph export --at S001", "--save-graph")
    invoke(original, "diff S001 S002", "--save-viewer")
    queries = ("status", "history", "show S001", "show S002", "diff S001 S002")
    baseline = [invoke(original, q) for q in queries]
    require(baseline[0]["active"] == "S002", "unexpected active version")
    require([(v["snapshot"], v["parent"]) for v in baseline[1]["versions"]] ==
            [("S001", None), ("S002", "S001")], "lineage")
    expected = hashes(original / project)
    for path in ("index.sqlite", "reports/S001/INDEX.md", "reports/S001-S002/graph.html", "exports/S001/graph.json"):
        require(Path(path) in expected, "missing " + path)

    def copy(source, target):
        shutil.copytree(source / project, target / project)
        require(hashes(target / project) == expected, "backup contents")

    copy(original, backup)
    copy(backup, trial)
    require([invoke(trial, q) for q in queries] == baseline, "trial inspection")
    sample.write_bytes(b"def price(): return 9\n")
    current = invoke(trial, "update")["manifest"]
    require((current["snapshot"], current["parent"]) == ("S003", "S002"), "trial lineage")
    require(invoke(trial, "show S001")["graph"] == baseline[2]["graph"], "historical graph")
    require(invoke(trial, "diff S002 S003")["files"][0]["key"] == "shop.py", "trial diff")
    trial_state = hashes(trial / project)
    copy(backup, restored)
    require([invoke(restored, q) for q in queries] == baseline, "restored responses")
    invoke(restored, "show S003", error="SNAPSHOT_NOT_FOUND")
    require(hashes(trial / project) == trial_state and sample.read_bytes() == b"def price(): return 9\n",
            "rollback changed trial or application")
    print("PASS v1 copy, trial S003, restore S001/S002, reports, exports and independent source")

    # Simulate an unsupported database identity only on a throwaway copy.
    foreign = base / "unknown"
    copy(backup, foreign)
    with closing(sqlite3.connect(foreign / project / "index.sqlite")) as db, db:
        db.execute("UPDATE identity SET version=2")
    rejected = hashes(foreign / project)
    for action in ("status", "history", "update"):
        invoke(foreign, action, error="INDEX_CORRUPT")
        require(hashes(foreign / project) == rejected, "unexpected write on unknown identity")
    for folder in (original, backup, restored):
        require(hashes(folder / project) == expected, "changed saved files")
    print("PASS unsupported identity rejected, original and backup unchanged")


if __name__ == "__main__":
    with TemporaryDirectory(dir=ROOT, prefix="P93 restore ") as tmp:
        check(Path(tmp).resolve())
