"""Replay through the installed CLI. Normalize only the synthetic project's ID."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
CLI = ROOT / "skills/read-codebase/scripts/read_codebase.py"
sys.path.insert(0, str(ROOT / "tests"))
from frontend_fixture import tickets
from test_operations import state


def check(base, save):
    root, output = base / "tickets", base / "index"
    for name, text in tickets().items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode())
    (root / ".env").write_bytes(b"API=PRIVATE_SENTINEL")

    def run(action, *args):
        frozen = action.startswith("frontend")
        before = state(root), state(output) if frozen else None
        cmd = [sys.executable, "-I", "-B"]
        if frozen:
            cmd.append("-S")
        cmd += [str(CLI), "--root", str(root), "--output", str(output),
                "--request", "/read-codebase " + action, *args]
        result = subprocess.run(cmd, cwd=root, capture_output=True, timeout=45, check=True)
        assert before == (state(root), state(output) if frozen else None)
        assert not result.stderr and b"PRIVATE_SENTINEL" not in result.stdout
        return result.stdout.decode() if "markdown" in args else json.loads(result.stdout)["data"]

    saved = run("read", "--profile", "structural")
    (root / "web/client.ts").write_bytes(b'export function saveTicket(){return fetch("/v2")}\n')
    second = run("update")
    assert second["run"]["metrics"]["reused"] == 3
    (root / "web/client.ts").unlink()
    historical = run("frontend --at S001")
    assert historical["active"] == "S002"
    assert historical["graph_hash"] == saved["manifest"]["graph_hash"]
    current = run("frontend")
    assert current["snapshot"] == "S002"
    request, = [f for f in current["facts"] if f["kind"] == "request"]
    assert (request["path"], request["method"]) == ("/v2", "GET")
    facts = historical["facts"]
    request, = [f for f in facts if f["kind"] == "request"]
    steps = [facts[i] for i in request["via"]] + [request]
    assert [s["kind"] for s in steps] == ["route", "renders", "event", "calls", "request"]
    assert all(a["target"] == b["source"] for a, b in zip(steps, steps[1:]))
    assert all(f["evidence"] for f in steps)
    assert request["unknown"] == ["env", "rewrite"]
    md = run("frontend --at S001", "--format", "markdown")
    assert "POST /tickets" in md and "GET /v2" not in md
    assert "L7" in md and "L2–3" in md
    assert all(b"PRIVATE_SENTINEL" not in p.read_bytes() for p in output.rglob("*") if p.is_file())
    example = HERE / "example" / "frontend.md"
    if save:
        example.parent.mkdir(exist_ok=True)
        with example.open("w", encoding="utf8", newline="\n") as stream:
            stream.write(md)
    assert md == example.read_text(encoding="utf8")
    print("PASS S001 -> S002,", len(facts), "facts,", len(historical["evidence"]), "proofs, Markdown and redaction")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable Python assertions")
    with TemporaryDirectory(dir=ROOT, prefix="p51-") as tmp:
        check(Path(tmp), sys.argv[1:] == ["--save-example"])
