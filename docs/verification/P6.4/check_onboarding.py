"""Reopen a synthetic project with a separately installed copy and reproduce sanitized examples."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "tests"))
from test_operations import state
from ticket_fixture import ticket_sources


def replay(base, save):
    source, output = base / "fixture", base / "external"
    for name, text in ticket_sources("C").items():
        path = source / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode())
    first, other = [shutil.copytree(ROOT / "skills/read-codebase", base / name) for name in ("one", "two")]

    def request(action, *, code=0, md=False, publish=False):
        before = state(source), state(output)
        cli = (first if publish else other) / "scripts/read_codebase.py"
        cmd = [sys.executable, "-I", "-B", str(cli), "--root", str(source), "--output", str(output),
               "--request", "/read-codebase " + action]
        if publish:
            cmd.append("--save-reports")
        else:
            cmd.insert(1, "-S")
        if md:
            cmd += ["--format", "markdown"]
        run = subprocess.run(cmd, capture_output=True, cwd=cli.parent, timeout=60)
        assert run.returncode == code and not run.stderr, run
        assert state(source) == before[0] and (publish or state(output) == before[1])
        return run.stdout.decode() if md else json.loads(run.stdout)["data"]

    def example(name, text, info):
        assert len(text.encode()) <= 8192
        assert info["project"] in text and info["summary_key"] in text
        normalized = text.replace(info["project"], "PROJECT").replace(info["summary_key"], "SUMMARY_KEY")
        dest = HERE / "example" / (name + ".md")
        if save:
            dest.parent.mkdir(exist_ok=True)
            dest.write_bytes(normalized.encode())
        assert normalized == dest.read_text(encoding="utf8")
        print("PASS", name, len(text.encode()), "bytes before normalization")

    baseline = request("deep", publish=True)
    manifest = baseline["manifest"]
    reports = output / manifest["project"] / "reports"
    old = state(reports / "S001")
    index = request("index --at S001")
    assert index["reusable"] and index["integrity"] == "ok"
    for k in ("project", "lane", "snapshot", "parent", "manifest_hash", "graph_hash", "config_hash"):
        assert index[k] == manifest[k]
    brief = index["summary"]
    assert brief["routes"][0]["path"] == "/tickets"
    assert len(json.dumps(brief, ensure_ascii=False, separators=(",", ":")).encode()) <= 6144
    example("INDEX", (reports / "S001/INDEX.md").read_text(encoding="utf8"), index)
    example("reopened", request("index --at S001", md=True), index)
    question = 'ask "Siapa boleh melihat tiket?"'
    answer = request(question + " --at S001")
    assert "owner" in str(answer["context"]["facts"]) and "runtime_unverified" in answer["gaps"]
    assert request('ask "Was the audit delivered?" --at S001')["status"] == "UNKNOWN"
    (source / "service/policy.py").write_bytes(b"def visible_rows(user, rows):\n    return []\n")
    stale = request("index", code=2)
    assert not stale["reusable"] and stale["summary"] is None
    assert stale["changes"]["changed"] == 1 and "service/routes.py" in stale["dependents"]
    example("invalidated", request("index", code=2, md=True), stale)
    updated = request("update", publish=True)
    assert updated["run"]["metrics"]["parsed"] == 1
    active = request("index")
    assert active["reusable"] and active["snapshot"] == "S002"
    assert active["summary_key"] != index["summary_key"]
    assert request("index --at S001", code=2)["summary"] is None
    assert "owner" not in str(request(question)["context"]["facts"])
    assert request(question + " --at S001")["context"] == answer["context"]
    assert old == state(reports / "S001") and (reports / "S002/INDEX.md").is_file()
    print("PASS S001 -> S002, new agent, caller unchanged, history preserved", stale["dependents"])


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions")
    start = monotonic()
    with TemporaryDirectory(dir=ROOT, prefix="p64-") as temp:
        replay(Path(temp), sys.argv[1:] == ["--save-example"])
    print("Elapsed", round(monotonic() - start, 3), "s")
