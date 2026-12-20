"""Reproduce the public read example and count internal parser work on a synthetic fan-out."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SCRIPTS = ROOT / "skills/read-codebase/scripts"
sys.path.insert(0, str(SCRIPTS))
import baseline
import python_structure


def public_example(folder):
    root = folder / "tiny"
    root.mkdir()
    output = folder / "outside"

    def read():
        command = [sys.executable, "-I", "-B", str(SCRIPTS / "read_codebase.py"), "--root", str(root),
                   "--output", str(output), "--request", "/read-codebase read", "--profile", "structural",
                   "--save-reports"]
        response = subprocess.run(command, check=True, capture_output=True, timeout=30)
        return json.loads(response.stdout)["data"]

    (root / "app.py").write_bytes(b"from service import serve\nserve()\n")
    (root / "service.py").write_bytes(b"from rules import allowed\ndef serve(): return allowed()\n")
    (root / "rules.py").write_bytes(b"def allowed(): return True\n")
    (root / "old.py").write_bytes(b"# moved\n")
    (root / "gone.py").write_bytes(b"# removed\n")
    (root / "unrelated.py").write_bytes(b"def other(): pass\n")
    first = read()
    (root / "rules.py").write_bytes(b"def allowed(): return False\n")
    (root / "old.py").rename(root / "new.py")
    (root / "gone.py").unlink()
    (root / "worker.py").write_bytes(b"from service import serve\n")
    second = read()
    assert second["run"]["actual"] == "full"
    assert second["manifest"]["parent"] == first["manifest"]["snapshot"] == "S001"
    assert second["delta"] == dict(added=["worker.py"], removed=["gone.py"], modified=["rules.py"],
                                   renamed=[dict(before="old.py", after="new.py")], ambiguous=[],
                                   affected=["app.py", "service.py"])
    report = output / second["run"]["project"] / "reports" / "S002"
    assert json.loads((report / "report.json").read_bytes())["data"] == second
    markdown = (report / "INDEX.md").read_text(encoding="utf-8")
    assert "old.py" in markdown and "app.py" in markdown
    sample = {k: second[k] for k in ("summary", "changes", "comparison_reason", "delta")}
    target = HERE / "example" / "delta.json"
    if sys.argv[1:] == ["--save-example"]:
        target.parent.mkdir(exist_ok=True)
        with target.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(json.dumps(sample, indent=2) + "\n")
    assert json.loads(target.read_bytes()) == sample
    print("PASS read S001 -> S002, JSON and Markdown")


def measure(folder):
    root = folder / "many"
    root.mkdir()
    output = folder / "index"
    base = root / "rules.py"
    base.write_bytes(b"def check(): return 1\n")
    for i in range(63):
        (root / f"client{i}.py").write_bytes(b"from rules import check\ndef call(): return check()\n")

    def scan(mode, expected, count, location=output):
        with patch.object(python_structure, "extract", wraps=python_structure.extract) as extract:
            start = perf_counter()
            response = baseline.create(root, location, requested=mode, structural=True)
            elapsed = 1000 * (perf_counter() - start)
            assert response["status"] == "ok", response["diagnostics"]
            data = response["data"]
            run = data["run"]
            assert run["actual"] == expected
            assert extract.call_count == run["metrics"]["parsed"] == count
            print(mode, expected, count, "extractions,", run["metrics"]["reused"], "cached,", round(elapsed), "ms")
            return data

    scan("read", "full", 64)
    base.write_bytes(b"def check(): return 2\n")
    updated = scan("update", "incremental", 1)
    assert len(updated["delta"]["affected"]) == 63
    reused = scan("update", "reuse", 0)
    clean = scan("read", "full", 64, folder / "clean")
    assert updated["graph"] == reused["graph"] == clean["graph"]
    assert not reused["delta"]["affected"]
    print("PASS 63 consumers, graph equals fresh read")


if __name__ == "__main__":
    with TemporaryDirectory(dir=ROOT, prefix="p32-proof-") as tmp:
        public_example(Path(tmp))
        measure(Path(tmp))
