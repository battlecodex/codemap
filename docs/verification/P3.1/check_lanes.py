"""Verify recovery across synthetic branch heads using only the public CLI."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[3]
CLI = ROOT / "skills/read-codebase/scripts/read_codebase.py"


def main():
    with TemporaryDirectory(dir=ROOT, prefix="p31-lanes-") as folder:
        root = Path(folder) / "source"
        output = Path(folder) / "index"
        head = root / ".git" / "HEAD"
        head.parent.mkdir(parents=True)
        source = root / "sample.py"

        def run(*args):
            cmd = [sys.executable, "-I", "-B", str(CLI), "--root", str(root),
                   "--output", str(output), *args]
            result = subprocess.run(cmd, check=True, capture_output=True, timeout=30)
            return json.loads(result.stdout)["data"]

        def select(branch):
            head.write_text(f"ref: refs/heads/{branch}\n", encoding="ascii")

        for branch, version, parent in (("main", "S001", None), ("other", "S002", None),
                                         ("main", "S003", "S001")):
            select(branch)
            source.write_text(f"def example_{version}(): pass\n", encoding="ascii")
            data = run("--request", "/read-codebase read", "--profile", "structural")
            manifest = data["manifest"]
            assert (manifest["snapshot"], manifest["parent"]) == (version, parent)
            assert manifest["lane"] == "branch/" + branch
        source.unlink()
        for branch, active in (("main", "S003"), ("other", "S002"), ("empty", None)):
            select(branch)
            result = run("--recover")
            assert result["lane"] == "branch/" + branch
            assert (result["checked_snapshots"], result["checked_lanes"]) == (3, 2)
            assert result["active"] == active
            assert run("--request", "/read-codebase status")["active"] == active
            print("PASS", result["lane"], active, "3 snapshots, 2 published lanes")


if __name__ == "__main__":
    main()
