"""Replay event queries without any broker, task library, worker or HTTP client."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
CLI = ROOT / "skills/read-codebase/scripts/read_codebase.py"
sys.path.insert(0, str(ROOT / "tests"))
from events_fixture import jobs
from test_operations import state


def check(base, save):
    root, out = base / "input", base / "external"
    for file, source in jobs().items():
        path = root / file
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_bytes(source.encode())
    (root / ".env").write_bytes(b"DB_URL=PRIVATE_SENTINEL")
    (root / "private.sqlite").write_bytes(b"PRIVATE_SENTINEL")

    def request(action, *flags):
        query = action.startswith(("events", "backend"))
        before = state(root), state(out) if query else None
        result = subprocess.run([sys.executable, "-I", "-B", "-S", str(CLI), "--root", str(root),
                                 "--output", str(out), "--request", "/read-codebase " + action, *flags],
                                cwd=root, capture_output=True, check=True, timeout=45)
        assert before == (state(root), state(out) if query else None)
        assert not result.stderr and b"PRIVATE_SENTINEL" not in result.stdout
        return result.stdout.decode() if "markdown" in flags else json.loads(result.stdout)["data"]

    saved = request("read", "--profile", "structural")
    task = root / "desk/tasks.py"
    task.write_bytes(task.read_bytes().replace(b'tickets.audit', b'tickets.logged'))
    assert request("update")["run"]["metrics"]["reused"] == 3
    task.unlink()
    assert request("update")["run"]["metrics"]["reused"] == 3
    old, new = request("events --at S001"), request("events --at S002")
    current = request("events")
    assert old["graph_hash"] == saved["manifest"]["graph_hash"]
    assert old["active"] == new["active"] == current["snapshot"] == "S003"
    assert not current["candidates"]
    assert "unresolved_task" in {u["reason"] for u in current["unresolved"]}
    endpoint, = request("backend --at S001")["endpoints"]
    for data, topic in ((old, "tickets.audit"), (new, "tickets.logged")):
        assert data["consumption"] is data["delivery"] is None
        link, = data["candidates"]
        source, worker = (data["facts"][link[k]] for k in ("publisher", "consumer"))
        assert link["status"] == "INFERRED" and source["topic"] == worker["topic"] == topic
        assert endpoint["handler"] == source["source"]
        assert data["counts"]["consumer"] == 2
        assert source["queue"] == worker["queue"] == "audit"
        assert [f["host"] for f in data["facts"] if f["kind"] == "external"] == ["hooks.invalid"]
        assert {f["max_retries"] for f in data["facts"] if f["kind"] == "retry"} == {2, 4}
        assert data["unresolved"][0]["reason"] == "no_consumer"
    assert endpoint["method"] == "POST" and endpoint["path"] == "/tickets"
    assert all(p in saved["graph"]["evidence"] for p in old["evidence"])
    for file in out.rglob("*"):
        if file.is_file():
            raw = file.read_bytes()
            assert b"PRIVATE_SENTINEL" not in raw and b"hidden.invalid" not in raw
    md = request("events --at S001", "--format", "markdown")
    assert all(k in md for k in ("tickets.audit", "hooks.invalid", "Delivery and consumption unknown", "INFERRED"))
    assert "tickets.logged" not in md
    example = HERE / "example/events.md"
    if save:
        example.parent.mkdir(exist_ok=True)
        with example.open("w", encoding="utf8", newline="\n") as stream:
            stream.write(md)
    assert example.read_text(encoding="utf8") == md
    print("PASS S001/S002/S003, rebinding, deletion, redaction, read-only queries, Markdown")
    print(len(old["facts"]), "facts,", len(old["evidence"]), "proofs,", old["counts"])


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable Python assertions")
    with TemporaryDirectory(dir=ROOT, prefix="p54-") as tmp:
        check(Path(tmp), sys.argv[1:] == ["--save-example"])
