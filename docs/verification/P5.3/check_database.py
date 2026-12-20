"""Reproduce the database view without SQLAlchemy, Redis, Alembic or live data."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
CLI = ROOT / "skills/read-codebase/scripts/read_codebase.py"
sys.path.insert(0, str(ROOT / "tests"))
from database_fixture import tickets
from test_operations import state


def check(base, save):
    root, out = base / "input", base / "external"
    for file, source in tickets().items():
        path = root / file
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_bytes(source.encode())
    (root / ".env").write_bytes(b"DB_URL=PRIVATE_SENTINEL")
    (root / "private.sqlite").write_bytes(b"PRIVATE_SENTINEL")

    def request(action, *flags):
        query = action.startswith(("database", "backend"))
        before = state(root), state(out) if query else None
        result = subprocess.run([sys.executable, "-I", "-B", "-S", str(CLI), "--root", str(root),
                                 "--output", str(out), "--request", "/read-codebase " + action, *flags],
                                cwd=root, capture_output=True, check=True, timeout=45)
        assert before == (state(root), state(out) if query else None)
        assert not result.stderr and b"PRIVATE_SENTINEL" not in result.stdout
        return result.stdout.decode() if "markdown" in flags else json.loads(result.stdout)["data"]

    saved = request("read", "--profile", "structural")
    model = root / "desk/models.py"
    model.write_bytes(model.read_bytes().replace(b'"tickets"', b'"issues"'))
    updated = request("update")
    assert updated["run"]["metrics"]["reused"] == 3
    model.unlink()
    old, new = request("database --at S001"), request("database")
    assert old["snapshot"] == "S001" and old["active"] == new["snapshot"] == "S002"
    assert old["graph_hash"] == saved["manifest"]["graph_hash"]
    assert old["live_schema"] is new["live_schema"] is None
    backend = request("backend --at S001")
    ep, = backend["endpoints"]
    assert ep["path"] == "/tickets" and ep["method"] == "GET"
    read, = [f for f in old["facts"] if f["kind"] == "read"]
    assert read["source"] in {edge["target"] for edge in ep["calls"]}
    for data, expected in ((old, "tickets"), (new, "issues")):
        assert {f["table"] for f in data["facts"] if f["kind"] in ("read", "write")} == {expected}
        assert {f["table"] for f in data["facts"] if f["kind"] == "migration"} == {"tickets"}
    assert all(p in saved["graph"]["evidence"] for p in old["evidence"])
    assert not any(b"PRIVATE_SENTINEL" in f.read_bytes() for f in out.rglob("*") if f.is_file())
    md = request("database --at S001", "--format", "markdown")
    assert "tickets" in md and "issues" not in md and "Live database state unknown" in md
    assert all(kind in md for kind in ("upgrade", "downgrade", "select", "update", "rollback", "redis"))
    example = HERE / "example/database.md"
    if save:
        example.parent.mkdir(exist_ok=True)
        with example.open("w", encoding="utf8", newline="\n") as stream:
            stream.write(md)
    assert example.read_text(encoding="utf8") == md
    print("PASS S001/S002, model binding, unchanged migration, backend, redaction, Markdown")
    print(len(old["facts"]), "facts,", len(old["evidence"]), "proofs,", old["counts"])


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable Python assertions")
    with TemporaryDirectory(dir=ROOT, prefix="p53-") as tmp:
        check(Path(tmp), sys.argv[1:] == ["--save-example"])
