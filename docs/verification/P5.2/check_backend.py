"""Replay two services in one synthetic root. No server or project imports."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
CLI = ROOT / "skills/read-codebase/scripts/read_codebase.py"
sys.path.insert(0, str(ROOT / "tests"))
from backend_fixture import services
from test_operations import state


def check(base, save):
    root, output = base / "sample", base / "external"
    for path, text in services().items():
        path = root / path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode())
    (root / ".env").write_bytes(b"SECRET=PRIVATE_SENTINEL")

    def request(action, *options):
        query = action.startswith("backend")
        before = state(root), state(output) if query else None
        command = [sys.executable, "-I", "-B", "-S", str(CLI), "--root", str(root),
                   "--output", str(output), "--request", "/read-codebase " + action, *options]
        result = subprocess.run(command, capture_output=True, check=True, timeout=45, cwd=root)
        assert not result.stderr and b"PRIVATE_SENTINEL" not in result.stdout
        assert before == (state(root), state(output) if query else None)
        return result.stdout.decode() if "markdown" in options else json.loads(result.stdout)["data"]

    saved = request("read", "--profile", "structural")
    path = root / "desk/group.py"
    path.write_bytes(path.read_bytes().replace(b"/v1", b"/v2"))
    updated = request("update")
    assert updated["run"]["metrics"]["reused"] == 4
    path.unlink()
    old, new = request("backend --at S001"), request("backend")
    assert old["active"] == new["snapshot"] == "S002" and old["snapshot"] == "S001"
    assert old["graph_hash"] == saved["manifest"]["graph_hash"]
    a, b = old["endpoints"]
    assert a["id"] != b["id"] and a["path"] == b["path"] == "/api/v1/desk/tickets/{id}"
    assert new["endpoints"][0]["path"] == "/api/v2/desk/tickets/{id}"
    assert new["endpoints"][1]["id"] == b["id"]
    assert not a["duplicate"] and not b["duplicate"]
    assert not b["checks"] and not b["dependencies"]
    checks = [old["facts"][i] for i in a["checks"]]
    assert {c["code"] for c in checks if c["kind"] == "error"} == {403, 404}
    assert all(p in saved["graph"]["evidence"] for p in old["evidence"])
    assert not any(b"PRIVATE_SENTINEL" in f.read_bytes() for f in output.rglob("*") if f.is_file())
    md = request("backend --at S001", "--format", "markdown")
    assert md.count("GET /api/v1/desk/tickets/") == 2 and "/v2" not in md
    assert "403" in md and "404" in md and "LookupError" in md
    example = HERE / "example/backend.md"
    if save:
        example.parent.mkdir(exist_ok=True)
        with example.open("w", encoding="utf8", newline="\n") as stream:
            stream.write(md)
    assert md == example.read_text(encoding="utf8")
    print("PASS two services, update, history after deletion, redaction and Markdown")
    print(len(old["facts"]), "facts,", len(old["evidence"]), "proofs,", len(old["unresolved"]), "unknowns")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable Python assertions")
    with TemporaryDirectory(dir=ROOT, prefix="p52-") as tmp:
        check(Path(tmp), sys.argv[1:] == ["--save-example"])
