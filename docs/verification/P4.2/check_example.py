"""Rebuild a synthetic ticket timeline and compare the offline viewer byte for byte."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "tests"))
from ticket_fixture import ticket_sources


def check(base):
    folder, output = base / "tickets", base / "external"

    def run(req, *opts):
        cmd = [sys.executable, "-I", "-B", str(ROOT / "skills/read-codebase/scripts/read_codebase.py"),
               "--root", str(folder), "--output", str(output), "--request", "/read-codebase " + req, *opts]
        result = subprocess.run(cmd, capture_output=True, check=True, timeout=45)
        return json.loads(result.stdout)["data"]

    for stage in "ABC":
        for path, content in ticket_sources(stage).items():
            p = folder / path
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(content.encode())
        if stage == "A":
            run("read", "--profile", "structural")
        else:
            run("update")
    data = run("architecture --at S003", "--save-viewer")
    example = HERE / "example" / "graph.html"
    raw = (output / data["project"] / data["viewer"]).read_bytes()
    public = raw.replace(data["project"].encode(), b"P-tickets")
    if sys.argv[1:] == ["--save-example"]:
        example.parent.mkdir(exist_ok=True)
        with example.open("xb") as stream:
            stream.write(public)
    if example.read_text(encoding="utf-8") != public.decode():
        raise SystemExit("Viewer differs from the published S003 example")
    print("PASS S003 matches the saved viewer after project ID normalization")


if __name__ == "__main__":
    with TemporaryDirectory(dir=ROOT, prefix="p42-") as tmp:
        check(Path(tmp))
