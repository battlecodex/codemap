"""Test-only black-box comparison of a CLI update and a clean read."""
from contextlib import closing
from hashlib import sha256
import json
import os
from pathlib import Path
import runpy
import sqlite3
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "skills/read-codebase/scripts/read_codebase.py"


def worker(root, output, action, profile):
    """One fresh interpreter per scan. Also catch transient source writes."""
    attempted = []

    def audit(event, args):
        if event == "sqlite3.connect":
            if not str(args[0]).startswith(output.as_uri() + "/"):
                attempted.append(event)
                raise AssertionError("unexpected index")
            return
        if event == "open":
            if not args[2] & (os.O_WRONLY | os.O_RDWR | os.O_APPEND | os.O_CREAT | os.O_TRUNC):
                return
        elif event not in ("os.mkdir", "os.remove", "os.rmdir", "os.rename", "os.link", "os.symlink",
                           "os.chmod", "os.utime", "os.truncate"):
            return
        for value in args[:2] if event in ("os.rename", "os.link", "os.symlink") else args[:1]:
            if isinstance(value, (str, bytes)) and Path(os.fsdecode(value)).resolve().is_relative_to(root):
                attempted.append(event)
                raise AssertionError("attempted target write")

    sys.addaudithook(audit)
    sys.argv = [str(CLI), "--root", str(root), "--output", str(output),
                "--request", "/read-codebase " + action, "--profile", profile]
    try:
        runpy.run_path(str(CLI), run_name="__main__")
    finally:
        if attempted:
            raise AssertionError(attempted)


def digest(value):
    payload = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    return sha256(payload.encode()).hexdigest()


def state(root):
    return {p.relative_to(root).as_posix(): (p.stat().st_mtime_ns, sha256(p.read_bytes()).hexdigest()
                                             if p.is_file() else None) for p in root.rglob("*")}


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def published(output, data):
    """Check the selected persisted objects without using the skill's loader."""
    m = data["manifest"]
    path = output / m["project"] / "index.sqlite"
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        active, = db.execute("SELECT snapshot FROM active WHERE lane=?", (m["lane"],)).fetchone()
        require(active == m["snapshot"] == data["run"]["active"], "unexpected active version")
        raw, checksum = db.execute("SELECT metadata,checksum FROM snapshots WHERE id=?", (active,)).fetchone()
        require(sha256(raw).hexdigest() == checksum, "header checksum")
        header = json.loads(raw)
        require(all(header[k] == v for k, v in m.items() if k not in ("profile", "files")), "saved manifest")
        for field, key in (("files", "manifest_hash"), ("profile", "config_hash"), ("graph", "graph_hash")):
            body, = db.execute("SELECT body FROM objects WHERE digest=?", (header[key],)).fetchone()
            require(sha256(body).hexdigest() == m[key], key)
            value = json.loads(body)
            if field == "graph":
                if m["profile"]["depth"] == "structural":
                    require(value == data["graph"], "saved graph")
                else:
                    require(not any(value.values()), "unexpected inventory graph")
                    data["graph"] = value
            else:
                require(value == m[field], "saved " + field)


def scan(root, output, action, profile, expected_state):
    require(state(root) == expected_state, "input changed before " + action)
    command = [sys.executable, "-I", "-B", str(Path(__file__).resolve()), str(root), str(output), action, profile]
    proc = subprocess.run(command, cwd=root, capture_output=True, timeout=60)
    require(state(root) == expected_state, "input changed during " + action)
    require(proc.returncode == 0 and not proc.stderr, f"{action} exited {proc.returncode}: {proc.stderr[-400:]}")
    response = json.loads(proc.stdout)
    require(response["operation"] == action and response["status"] == "ok", "unsuccessful operation")
    data = response["data"]
    require(data["manifest"]["profile"]["depth"] == profile, "unexpected profile")
    published(output, data)
    return data


def facts(data):
    """Keep ordered facts intact, including multiplicity, proof IDs and file hashes."""
    m = data["manifest"]
    return dict(schema=m["schema"], lane=m["lane"], git=m["git"], files=m["files"], profile=m["profile"],
                coverage=m["coverage"], scan_coverage=data["coverage"], analysis=data.get("analysis"),
                languages=data["languages"], stack=data["stack"], pruned=data["pruned"],
                graph=data["graph"], manifest_hash=m["manifest_hash"], config_hash=m["config_hash"],
                graph_hash=m["graph_hash"])


def compare(update, clean, inputs):
    left, right = facts(update), facts(clean)
    for key in left:
        if key == "graph":
            for field in sorted(left[key].keys() | right[key].keys()):
                require(field in left[key] and field in right[key] and left[key][field] == right[key][field],
                        "different graph." + field)
        else:
            require(left[key] == right[key], "different " + key)

    # Independent checks also catch identical mistakes on both paths.
    for name, field in (("graph", "graph_hash"), ("profile", "config_hash"), ("files", "manifest_hash")):
        require(digest(left[name]) == left[field], "wrong " + field)
    files = left["files"]
    paths = [f["path"] for f in files]
    require(paths == sorted(set(paths)), "unordered or duplicate file")
    hashes = {f["path"]: f["hash"] for f in files}
    require(all(inputs[p][1] == h for p, h in hashes.items()), "input hash mismatch")
    require(left["coverage"] == left["scan_coverage"] and left["coverage"]["parsed"] == len(files), "coverage")
    g = left["graph"]
    for group in ("nodes", "evidence"):
        ids = [x["id"] for x in g[group]]
        require(ids == sorted(set(ids)), "unordered or duplicate " + group)
    edges = [(e["source"], e["kind"], e["target"]) for e in g["edges"]]
    require(edges == sorted(set(edges)), "unordered or duplicate edges")
    for group in ("imports", "exports", "unresolved", "frontend", "backend", "database", "events"):
        keys = [json.dumps(x, sort_keys=True, ensure_ascii=False, separators=(",", ":")) for x in g.get(group, [])]
        require(keys == sorted(keys), "unordered " + group)
    nodes = {n["id"]: n for n in g["nodes"]}
    proofs = {e["id"] for e in g["evidence"]}
    for proof in g["evidence"]:
        require(hashes[proof["path"]] == proof["hash"], "stale proof")
    for group in ("nodes", "edges", "imports", "exports", "unresolved", "frontend", "backend", "database", "events"):
        for item in g.get(group, []):
            require(item["evidence"] and set(item["evidence"]) <= proofs, "missing evidence")
            for field in ("source", "target", "module_id"):
                if field in item:
                    require(item[field] in nodes, "dangling " + field)
    for cycle in g.get("cycles", []):
        require(all(nodes[node]["kind"] == "module" for node in cycle), "unknown cycle member")


def pair(root, history, reference, profile):
    """A reference index is single use and cannot see the incremental database."""
    require(not reference.exists() and not reference.is_relative_to(history)
            and not history.is_relative_to(reference), "reference must be fresh and separate")
    inputs = state(root)
    update = scan(root, history, "update", profile, inputs)
    require(not reference.exists(), "reference prepopulated by update")
    clean = scan(root, reference, "read", profile, inputs)
    run = clean["run"]
    require(run["actual"] == "full" and run["snapshot"] == "S001" and run["base"] is None
            and clean["manifest"]["parent"] is None and run["metrics"].get("reused", 0) == 0,
            "reference was not a clean full read")
    compare(update, clean, inputs)
    return update


if __name__ == "__main__":
    worker(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], sys.argv[4])
