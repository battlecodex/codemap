"""Replay two impact queries after a change and after source deletion. No fixture is executed."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
CLI = ROOT / "skills/read-codebase/scripts/read_codebase.py"
sys.path.insert(0, str(ROOT / "tests"))
from layers_fixture import application
from test_operations import state
from ticket_fixture import ticket_sources


def check(base, files, term, example, changed, remove, save):
    root, index = base / "input", base / "external"
    for name, content in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content.encode())

    def request(action, *flags):
        query = action.startswith("impact")
        before = state(root), state(index) if query else None
        cmd = [sys.executable, "-I", "-B", str(CLI), "--root", str(root), "--output", str(index),
               "--request", "/read-codebase " + action, *flags]
        if query:
            cmd.insert(1, "-S")
        result = subprocess.run(cmd, cwd=root, capture_output=True, check=True, timeout=60)
        assert before == (state(root), state(index) if query else None)
        assert not result.stderr and b"PRIVATE_SENTINEL" not in result.stdout
        return result.stdout.decode() if "markdown" in flags else json.loads(result.stdout)["data"]

    saved = request("deep")
    action = "impact " + json.dumps(term)
    first = request(action)
    path = root / changed
    content = path.read_bytes()
    assert content.count(remove) == 1
    path.write_bytes(content.replace(remove, b""))
    update = request("update")
    assert update["run"]["metrics"]["parsed"] == 1
    assert update["manifest"]["profile"]["depth"] == "deep"
    path.unlink()
    current, previous = request(action), request(action + " --at S001")
    assert previous["snapshot"] == "S001" and previous["active"] == current["snapshot"] == "S002"
    assert current["graph_hash"] == update["manifest"]["graph_hash"]
    assert previous["graph_hash"] == saved["manifest"]["graph_hash"]
    assert first == dict(previous, active="S001")
    assert not current["contracts"] and not current["http_candidates"]
    contract, = previous["contracts"]
    assert contract["path"] == "/tickets" and len(previous["http_candidates"]) == 1
    assert previous["plan"]["status"] == "PLANNED" and not previous["plan"]["applied"]
    assert {r["basis"] for r in previous["test_candidates"]} == {"calls", "import_only"}
    assert not previous["truncated"]
    proofs = {p["id"]: p for p in saved["graph"]["evidence"]}
    refs = {p["id"] for p in previous["evidence"]}
    assert all(proofs[p["id"]] == p for p in previous["evidence"])
    assert all(set(n["evidence"]) <= refs for n in previous["nodes"])
    for group in ("direct_callers", "transitive", "references", "related", "test_candidates",
                  "contracts", "http_candidates", "async_candidates", "unresolved"):
        for row in previous[group]:
            assert row["evidence"] and set(row["evidence"]) <= refs
    calls = {(e["source"], e["target"]): e["evidence"] for e in saved["graph"]["edges"] if e["kind"] == "calls"}
    for row in previous["direct_callers"] + previous["transitive"]:
        assert row["distance"] == len(row["path"]) - 1 and row["path"][-1] == previous["focus"]
        path_proof = {p for edge in zip(row["path"], row["path"][1:]) for p in calls[edge]}
        assert path_proof == set(row["evidence"])
    md = request(action + " --at S001", "--format", "markdown")
    assert "PLANNED" in md and "routing unverified" in md
    assert "No change applied" in md
    if example == "audit":
        assert len(previous["async_candidates"]) == 1
        assert "record_audit" in md.replace("\\", "") and "Board" in md
        assert len(current["async_candidates"]) == 1
    else:
        assert "403" in md and "TicketForm" in md
        assert any(r["module"] == "tests/test_api.py" for r in previous["transitive"])
    assert not any(b"PRIVATE_SENTINEL" in p.read_bytes() for p in index.rglob("*") if p.is_file())
    file = HERE / "example" / (example + ".md")
    if save:
        file.parent.mkdir(exist_ok=True)
        file.write_bytes(md.encode())
    assert file.read_text(encoding="utf8") == md
    print("PASS", example, {k: len(previous[k]) for k in
          ("direct_callers", "transitive", "test_candidates", "contracts", "http_candidates", "async_candidates")},
          len(refs), "proofs")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions")
    with TemporaryDirectory(dir=ROOT, prefix="p62-") as tmp:
        save = sys.argv[1:] == ["--save-example"]
        tickets = ticket_sources("C")
        tickets.update({
            "tests/test_api.py": "from service.routes import list_tickets\ndef test_list(user): return list_tickets(user)\n",
            "tests/test_import.py": "from service.events import emit_audit\nraise RuntimeError('PRIVATE_SENTINEL')\n",
        })
        check(Path(tmp) / "a", tickets, "emit_audit", "audit", "service/routes.py", b"    emit_audit()\n", save)
        form = application()
        form.update({
            "tests/test_api.py": "from desk.api import create\ndef test_post(db, cache): create(db, cache)\n",
            "tests/test_import.py": "from desk.storage import change\nraise RuntimeError('PRIVATE_SENTINEL')\n",
        })
        check(Path(tmp) / "b", form, "desk/storage.py::change", "storage", "desk/api.py",
              b"    change(db, cache)\n", save)
