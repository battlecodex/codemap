"""Regenerate verified pairs in disposable folders. Never read the example project."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
CLI = ROOT / "skills/read-codebase/scripts/read_codebase.py"
sys.path.insert(0, str(ROOT / "tests"))
from ticket_fixture import ticket_sources
from test_operations import state


def replay(base, limited):
    root, output = base / "tickets", base / "external"
    root.mkdir()

    def request(action, *opts, expected=0):
        before = state(root)
        result = subprocess.run([sys.executable, "-I", "-B", str(CLI), "--root", str(root),
                                 "--output", str(output), "--request", "/read-codebase " + action, *opts],
                                cwd=root, capture_output=True, timeout=45)
        if result.returncode != expected or before != state(root):
            raise RuntimeError(action, result.stdout[:300])
        return json.loads(result.stdout)["data"]

    for stage in ("AB" if limited else "ABC"):
        for name, text in ticket_sources(stage).items():
            path = root / name
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(text.encode())
        if stage == "A":
            request("read", "--profile", "structural")
        else:
            if limited:
                (root / ".read-codebaseignore").write_bytes(b"web/\n")
                (root / "local.py").write_bytes(b"def work(): pass\ndef main(): work()\n")
            request("update")
    pair = "diff S001 S002" if limited else "diff S001 S003"
    data = request(pair, "--save-viewer", expected=2 if limited else 0)
    return (output / data["project"] / data["viewer"]).read_bytes().replace(data["project"].encode(), b"P-tickets")


if __name__ == "__main__":
    for limited in (False, True):
        with TemporaryDirectory(dir=ROOT, prefix="p43-") as tmp:
            public = replay(Path(tmp), limited)
        example = HERE / "example" / ("limited.html" if limited else "graph.html")
        if sys.argv[1:] == ["--save-example"]:
            example.parent.mkdir(exist_ok=True)
            with example.open("xb") as stream:
                stream.write(public)
        if example.read_text(encoding="utf8") != public.decode():
            raise SystemExit("Viewer differs from " + example.name)
        print("PASS", example.name, "matches CLI after project ID normalization")
