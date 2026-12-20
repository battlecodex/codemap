"""Reproduce public Markdown from synthetic deep snapshots, with all queries offline."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
CLI = ROOT / "skills/read-codebase/scripts/read_codebase.py"
sys.path.insert(0, str(ROOT / "tests"))
from test_operations import state
from ticket_fixture import ticket_sources
from layers_fixture import application


def check(base, files, term, output_name, save):
    root, output = base / "input", base / "history"
    for file, text in files.items():
        p = root / file
        p.parent.mkdir(exist_ok=True, parents=True)
        p.write_bytes(text.encode())

    def request(action, *flags, store=None):
        out = store or output
        query = action.startswith("flow")
        before = state(root), state(out) if query else None
        command = [sys.executable, "-I", "-B", str(CLI), "--root", str(root), "--output", str(out),
                   "--request", "/read-codebase " + action, *flags]
        if query:
            command.insert(1, "-S")
        result = subprocess.run(command, cwd=root, capture_output=True, check=True, timeout=60)
        assert before == (state(root), state(out) if query else None)
        assert not result.stderr and b"PRIVATE_SENTINEL" not in result.stdout
        return result.stdout.decode() if "markdown" in flags else json.loads(result.stdout)["data"]

    first = request("deep", "--save-reports")
    saved = output / first["manifest"]["project"] / "reports/S001"
    assert json.loads((saved / "report.json").read_bytes())["data"]["flows"] == first["flows"]
    assert "Static flows" in (saved / "INDEX.md").read_text(encoding="utf8")
    if output_name == "tickets":
        p = root / "service/routes.py"
        p.write_bytes(p.read_bytes().replace(b'"items"', b'"results"'))
    else:
        p = root / "desk/auth.py"
        p.write_bytes(p.read_bytes().replace(b"403", b"409"))
    update = request("update")
    clean = request("deep", store=base / "clean")
    assert update["run"]["metrics"]["parsed"] == 1
    assert update["graph"] == clean["graph"] and update["flows"] == clean["flows"]
    assert first["flows"] != update["flows"]
    p.unlink()
    action = "flow " + json.dumps(term)
    current = request(action)
    older = request(action + " --at S001")
    assert older["snapshot"] == "S001" and older["active"] == current["snapshot"] == "S002"
    assert older["flows"] == first["flows"] and current["flows"] == update["flows"]
    assert older["graph_hash"] == first["manifest"]["graph_hash"]
    for item in older["evidence"]:
        assert item in first["graph"]["evidence"]
    flow, = older["flows"]
    md = request(action + " --at S001", "--format", "markdown")
    if output_name == "tickets":
        assert all(x in md for x in ("owner == user.id", "Client status 401", "empty list", "tickets.listed",
                                    "Return fields items", "response.items"))
        assert "Return fields results" not in md
        assert any("Return fields results" in x["label"] for x in current["flows"][0]["steps"])
    else:
        assert all(x in md for x in ("403", "rollback", "onSubmit", "commit", "tickets.audit"))
        assert "409 raised" not in md
    assert not any(b"PRIVATE_SENTINEL" in f.read_bytes() for f in output.rglob("*") if f.is_file())
    example = HERE / "example" / (output_name + ".md")
    if save:
        example.parent.mkdir(exist_ok=True)
        example.write_bytes(md.encode())
    assert example.read_text(encoding="utf8") == md
    print("PASS", output_name, {k: len(flow[k]) for k in ("steps", "alternatives", "async_candidates")},
          len(older["evidence"]), "proofs")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable Python assertions")
    with TemporaryDirectory(dir=ROOT, prefix="p61-") as temp:
        save = sys.argv[1:] == ["--save-example"]
        check(Path(temp) / "tickets", ticket_sources("C"), "Daftar tiket", "tickets", save)
        check(Path(temp) / "form", application(), "Create a ticket", "form", save)
