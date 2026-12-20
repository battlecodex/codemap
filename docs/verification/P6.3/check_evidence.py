"""Reproduce a static question and two verification reports with disposable source files."""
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


def replay(base, save):
    project, output = base / "input", base / "index"
    for name, text in ticket_sources("C").items():
        path = project / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode())
    doc = project / "README.md"
    doc.write_bytes(b"# Ticket API\nPOST /tickets\nPRIVATE_SENTINEL\n")

    def request(expr, status=0, example=None):
        before = state(project), state(output)
        cmd = [sys.executable, "-I", "-B", str(CLI), "--root", str(project), "--output", str(output),
               "--request", "/read-codebase " + expr]
        query = expr.startswith(("ask", "verify"))
        if query:
            cmd.insert(1, "-S")
        if example:
            cmd += ["--format", "markdown"]
        result = subprocess.run(cmd, cwd=project, capture_output=True, timeout=60)
        assert result.returncode == status and not result.stderr, result
        assert b"PRIVATE_SENTINEL" not in result.stdout
        assert before[0] == state(project)
        if query:
            assert before[1] == state(output)
        if not example:
            return json.loads(result.stdout)["data"]
        path = HERE / "example" / (example + ".md")
        if save:
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(result.stdout)
        assert result.stdout.decode() == path.read_text(encoding="utf8")
        return result.stdout.decode()

    saved = request("deep")
    conflict = request("verify", 2)
    assert conflict["freshness"] == "current" and conflict["conflicts"][0]["registered"] == ["GET"]
    assert "POST /tickets" in request("verify", 2, "conflict")
    doc.write_bytes(b"GET /tickets\n")
    policy = project / "service/policy.py"
    policy.write_bytes(b"def visible_rows(user, rows):\n    return []\n")
    request("update")
    assert request("verify")["freshness"] == "current"
    expr = 'ask "Siapa boleh melihat tiket?"'
    assert "admin" not in str(request(expr)["context"])
    policy.unlink()
    report = request(expr + " --at S001")
    assert report["active"] == "S002" and report["snapshot"] == "S001"
    context = report["context"]
    assert all(p in saved["graph"]["evidence"] for p in context["evidence"])
    assert "owner" in request(expr + " --at S001", 0, "access")
    stale = request("verify --at S001", 2)
    assert stale["integrity"] == "ok" and stale["freshness"] == "stale" and not stale["conflicts"]
    assert stale["changes"] == dict(added=0, changed=1, unavailable=1)
    assert "policy.py" in request("verify --at S001", 2, "history")
    assert not any(b"PRIVATE_SENTINEL" in p.read_bytes() for p in output.rglob("*") if p.is_file())
    print("PASS S001 -> S002, question, current and stale evidence, Markdown, redaction and read-only queries")
    print(report["budget"], {k: len(v) for k, v in context.items()}, stale["stale_evidence"], "stale proofs")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions")
    with TemporaryDirectory(dir=ROOT, prefix="p63-") as tmp:
        replay(Path(tmp), sys.argv[1:] == ["--save-example"])
