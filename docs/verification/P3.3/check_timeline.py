"""H01–H04 through the installed CLI. No target imports, servers or network."""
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


def check(folder):
    root = folder / "ticket sample"
    output = folder / "external"

    def apply_stage(stage):
        for name, source in ticket_sources(stage).items():
            path = root / name
            path.parent.mkdir(exist_ok=True, parents=True)
            if not path.exists() or path.read_bytes() != source.encode():
                path.write_bytes(source.encode())

    def request(action, *args, md=False):
        before = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
        command = [sys.executable, "-I", "-B", str(CLI), "--root", str(root), "--output", str(output),
                   "--request", "/read-codebase " + action, "--format", "markdown" if md else "json", *args]
        result = subprocess.run(command, capture_output=True, timeout=45)
        assert result.returncode == 0, result.stdout[:400]
        assert before == {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
        return result.stdout.decode() if md else json.loads(result.stdout)["data"]

    apply_stage("A")
    a = request("read", "--profile", "structural")
    apply_stage("B")
    b = request("update")
    apply_stage("C")
    c = request("read", "--profile", "structural")
    d = request("update")
    snapshots = [a, b, c, d]
    assert [s["run"]["metrics"]["parsed"] for s in snapshots] == [5, 2, 8, 0]
    assert [s["run"]["actual"] for s in snapshots] == ["full", "incremental", "full", "reuse"]
    assert c["graph"] == d["graph"] and c["manifest"]["graph_hash"] == d["manifest"]["graph_hash"]
    assert b["delta"]["added"] == ["service/policy.py"]
    assert c["delta"]["added"] == ["service/events.py", "worker/audit.py"]
    assert b["delta"]["modified"] == c["delta"]["modified"] == ["service/routes.py"]
    rows = request("history")["versions"]
    assert [row["parent"] for row in rows] == [None, "S001", "S002", "S003"]
    assert [row["coverage"]["parsed"] for row in rows] == [5, 6, 8, 8]
    for row, source in zip(rows, snapshots):
        assert row["architecture"] == source["architecture"]
        assert request("show " + row["snapshot"])["graph"] == source["graph"]
        print(row["snapshot"], row["actual"], row["summary"], row["coverage"]["parsed"], "files")
    ac = request("diff S001 S003")
    bc = request("diff S002 S003")
    cd = request("diff S003 S004")
    assert len(ac["files"]) == 4 and len(bc["files"]) == 3
    assert not any(cd[key] for key in ("files", "structure", "evidence_changes", "impact"))
    names = {node["id"]: node["name"] for node in c["graph"]["nodes"]}

    def calls(data):
        return {names[row["after"]["target"]] for row in data["structure"]
                if row["kind"] == "added" and row["after"]["kind"] == "calls"}
    assert {"visible_rows", "emit_audit"} <= calls(ac)
    assert "emit_audit" in calls(bc) and "visible_rows" not in calls(bc)
    assert "record_audit" not in calls(ac)
    assert ac["contracts"] is None and ac["flows"] is None
    assert request("status")["active"] == "S004"
    # Replace only the machine-specific project ID with the public fixture label.
    md = request("diff S001 S003", md=True).replace(ac["project"], "P-tickets")
    target = HERE / "example" / "diff.md"
    if sys.argv[1:] == ["--save-example"]:
        target.parent.mkdir(exist_ok=True)
        with target.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(md)
    assert md == target.read_text(encoding="utf-8")
    print("PASS H01-H04 structural checks, endpoints, evidence-backed graph and Markdown")


if __name__ == "__main__":
    with TemporaryDirectory(dir=ROOT, prefix="p33-timeline-") as tmp:
        check(Path(tmp))
