"""Local SQLite snapshot storage. Keep shared objects independent of publication time."""
from contextlib import closing, contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
import stat

from inventory import link


class StoreError(Exception):
    """Stable, non-sensitive error code."""


def require(condition):
    if not condition:
        raise StoreError("INDEX_CORRUPT")


def index(records):
    by_id = {record["id"]: record for record in records}
    require(len(by_id) == len(records) and all(isinstance(i, str) for i in by_id))
    return by_id


def validate_graph(graph, files):
    require(all(isinstance(graph[k], list) for k in ("nodes", "edges", "evidence", "unresolved")))
    nodes = index(graph["nodes"])
    proofs = index(graph["evidence"])
    hashes = {f["path"]: f["hash"] for f in files}
    require(len(hashes) == len(files))
    triples = set()
    for p in proofs.values():
        start, end = p["lines"]
        require(type(start) is int and type(end) is int and isinstance(p["symbol"], str))
        require(p["path"] in hashes and p["hash"] == hashes[p["path"]] and 1 <= start <= end)
    require(isinstance(graph.get("frontend", []), list))
    require(isinstance(graph.get("backend", []), list))
    require(isinstance(graph.get("database", []), list))
    require(isinstance(graph.get("events", []), list))
    require(isinstance(graph.get("control", []), list))
    for key in ("nodes", "edges", "imports", "exports", "unresolved", "frontend", "backend", "database", "events", "control"):
        for item in graph.get(key, []):
            require(item["evidence"] and all(i in proofs for i in item["evidence"]))
            if key == "nodes":
                require(item["module"] in hashes and isinstance(item["name"], str) and isinstance(item["kind"], str))
            else:
                require(item["source"] in nodes)
            if "target" in item or key == "edges":
                require(item["target"] in nodes)
            if "module_id" in item:
                require(nodes[item["module_id"]]["kind"] == "module")
            if key == "edges":
                triple = item["source"], item["kind"], item["target"]
                require(triple not in triples and isinstance(item["status"], str))
                triples.add(triple)
                if item["kind"] == "calls":
                    module = nodes[item["source"]]["module"]
                    require(any(proofs[i].get("role") == "call" and proofs[i]["path"] == module
                                for i in item["evidence"]))
            if key == "unresolved":
                require(isinstance(item["reason"], str) and "target" not in item)
            if key in ("backend", "database", "events", "control"):
                require(item["site"] in item["evidence"] and proofs[item["site"]].get("role") == key)
                require(proofs[item["site"]]["path"] == nodes[item["source"]]["module"])
            if key == "backend":
                require("owner" not in item or item["owner"] in nodes)
                require("scope" not in item or item["scope"] in proofs)
                require("condition" not in item or item["condition"] in proofs)
            if key in ("frontend", "backend", "database", "events", "control"):
                require(item["status"] in ("EXTRACTED", "INFERRED", "UNKNOWN") and isinstance(item["kind"], str))
                require(any(proofs[i]["path"] == nodes[item["source"]]["module"] for i in item["evidence"]))
    for group in graph.get("cycles", []):
        require(all(nodes[i]["kind"] == "module" for i in group))
    return nodes, proofs


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False,
                      separators=(",", ":")).encode("utf-8")


def digest(value):
    return sha256(canonical(value)).hexdigest()


def project_id(root):
    return "P-" + sha256(os.fsencode(os.path.normcase(str(root)))).hexdigest()


def safe_store(root, output, project, *, create=False):
    """Validate canonical storage parents, database and SQLite sidecars."""
    if root.resolve(strict=True) != root or output.resolve(strict=False) != output:
        raise StoreError("UNSAFE_OUTPUT")
    folder = output / project
    if folder.is_relative_to(root) or root.is_relative_to(folder):
        raise StoreError("UNSAFE_OUTPUT")
    if create:
        output.mkdir(mode=0o700, parents=True, exist_ok=True)
        if output.resolve(strict=True) != output:
            raise StoreError("UNSAFE_OUTPUT")
        folder.mkdir(mode=0o700, exist_ok=True)
    if link(folder.lstat()) or folder.resolve(strict=True) != folder or not folder.is_dir():
        raise StoreError("UNSAFE_OUTPUT")
    path = folder / "index.sqlite"
    for suffix in ("", "-journal", "-wal", "-shm"):
        item = path.with_name(path.name + suffix)
        try:
            info = item.lstat()
        except FileNotFoundError:
            continue
        if link(info) or info.st_nlink != 1 or not stat.S_ISREG(info.st_mode):
            raise StoreError("UNSAFE_OUTPUT")
    return path


@contextmanager
def connect(root, output, project, *, existing=False):
    """Reserve the project before scanning. Closing rolls back uncommitted staging."""
    try:
        path = safe_store(root, output, project, create=not existing)
        if existing:
            path.lstat()
    except FileNotFoundError:
        raise StoreError("NO_BASELINE") from None
    mode = "rw" if existing else "rwc"
    with closing(sqlite3.connect(path.as_uri() + "?mode=" + mode, uri=True, timeout=0)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA synchronous=FULL")
        # Keep uncommitted pages off the main file while readers use the old snapshot.
        db.execute("PRAGMA cache_spill=OFF")
        db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT 1 FROM sqlite_master LIMIT 1").fetchone() is None:
            if existing:
                raise StoreError("NO_BASELINE")
            # Only a new index needs a durable bootstrap. Even an empty
            # IMMEDIATE commit can require an exclusive lock on an existing DB.
            with db:
                db.execute("CREATE TABLE identity(project TEXT PRIMARY KEY, version INTEGER NOT NULL)")
                db.execute("INSERT INTO identity VALUES (?, 1)", (project,))
                db.execute("CREATE TABLE objects(digest TEXT PRIMARY KEY, body BLOB NOT NULL)")
                db.execute("CREATE TABLE runs(id TEXT PRIMARY KEY, body BLOB NOT NULL)")
                db.execute("""CREATE TABLE snapshots(
                    seq INTEGER PRIMARY KEY, id TEXT UNIQUE NOT NULL,
                    metadata BLOB NOT NULL, checksum TEXT NOT NULL)""")
                db.execute("""CREATE TABLE active(
                    lane TEXT PRIMARY KEY, snapshot TEXT NOT NULL REFERENCES snapshots(id))""")
            db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT project,version FROM identity").fetchall() != [(project, 1)]:
            raise StoreError("INDEX_CORRUPT")
        yield db


def pointer(db, lane):
    row = db.execute("SELECT snapshot FROM active WHERE lane=?", (lane,)).fetchone()
    return row[0] if row else None


@contextmanager
def readonly(root, output, project):
    """Open an existing snapshot under a consistent, read-only transaction."""
    try:
        path = safe_store(root, output, project)
        path.lstat()
    except FileNotFoundError:
        yield None
        return
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=0)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        if db.execute("SELECT project,version FROM identity").fetchall() != [(project, 1)]:
            raise StoreError("INDEX_CORRUPT")
        yield db


def latest_run(db, project, lane):
    # Keep compatibility with P1.3 where the lane is stored in the JSON body.
    for run_id, body in db.execute("SELECT id,body FROM runs ORDER BY rowid DESC"):
        run = json.loads(body)
        if run["run"] != run_id or run["project"] != project:
            raise StoreError("INDEX_CORRUPT")
        if run["lane"] == lane:
            return run
    return None


def checked_record(db, snapshot):
    row = db.execute("SELECT seq,metadata,checksum FROM snapshots WHERE id=?", (snapshot,)).fetchone()
    require(row and row[0] > 0 and snapshot == f"S{row[0]:03d}")
    require(isinstance(row[1], bytes) and sha256(row[1]).hexdigest() == row[2])
    meta = json.loads(row[1])
    require(type(meta["schema"]) is int)
    if meta["schema"] != 1:
        raise StoreError("UNSUPPORTED_SCHEMA")
    require(meta["snapshot"] == snapshot)
    record = db.execute("SELECT body FROM runs WHERE id=?", (meta["run"],)).fetchone()
    require(record and isinstance(record[0], bytes))
    # Successful runs from P1 and P2 predate the optional run checksum.
    if "run_hash" in meta:
        require(sha256(record[0]).hexdigest() == meta.pop("run_hash"))
    run = json.loads(record[0])
    require(all(run[k] == meta[k] for k in ("schema", "run", "project", "lane", "snapshot")))
    require(run["status"] == "ok" and run["active"] == snapshot and run["base"] == meta["parent"])
    return row[0], meta, run


def checked_header(db, snapshot):
    seq, meta, _ = checked_record(db, snapshot)
    return seq, meta


def load_manifest(db, snapshot, *, include_graph=False):
    seq, manifest = checked_header(db, snapshot)
    manifest.pop("syntax_hash", None)
    if manifest["parent"] is not None:
        prior_seq, parent = checked_header(db, manifest["parent"])
        require(prior_seq < seq and all(parent[k] == manifest[k] for k in ("lane", "project")))
    for key, field in (("manifest_hash", "files"), ("config_hash", "profile"),
                       ("graph_hash", "graph" if include_graph else None)):
        value = db.execute("SELECT body FROM objects WHERE digest=?", (manifest[key],)).fetchone()
        if not value or not isinstance(value[0], bytes) or sha256(value[0]).hexdigest() != manifest[key]:
            raise StoreError("INDEX_CORRUPT")
        if field:
            manifest[field] = json.loads(value[0])
    return manifest


def syntax_hash(rows):
    # TS caches now include unbound UI facts. Never reuse earlier guard records
    # lacking lexical identifiers, even when the saved graph is still readable.
    version = "syntax-cache-1"
    if any(path.lower().endswith((".tsx", ".ts", ".cts", ".mts")) for path in rows):
        version = "syntax-cache-2"
    return digest([version, {path: sha256(body).hexdigest() for path, body in rows.items()}])


def load_syntax(db, parent):
    """A cache miss can trigger a full parse. A corrupt parent must still fail."""
    _, header = checked_header(db, parent["snapshot"])
    if "syntax_hash" not in header or not db.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='syntax_cache'").fetchone():
        return None
    rows = dict(db.execute("SELECT path,body FROM syntax_cache WHERE lane=?", (parent["lane"],)))
    if any(not isinstance(p, str) or not isinstance(b, bytes) for p, b in rows.items()):
        return None
    if syntax_hash(rows) != header["syntax_hash"]:
        return None
    files = {f["path"]: f["hash"] for f in parent["files"]}
    return {p: (files[p], body) for p, body in rows.items()}


def stage_syntax(db, manifest, rows):
    """Replace only the active lane's disposable cache in the publication transaction."""
    require(db.in_transaction)
    lane = manifest["lane"]
    if rows is None:
        if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='syntax_cache'").fetchone():
            db.execute("DELETE FROM syntax_cache WHERE lane=?", (lane,))
        return
    db.execute("""CREATE TABLE IF NOT EXISTS syntax_cache(
        lane TEXT NOT NULL, path TEXT NOT NULL, body BLOB NOT NULL, PRIMARY KEY(lane,path))""")
    old = {r[0] for r in db.execute("SELECT path FROM syntax_cache WHERE lane=?", (lane,))}
    db.executemany("DELETE FROM syntax_cache WHERE lane=? AND path=?", ((lane, p) for p in old - rows.keys()))
    db.executemany("""INSERT INTO syntax_cache VALUES (?,?,?)
                      ON CONFLICT(lane,path) DO UPDATE SET body=excluded.body
                      WHERE syntax_cache.body IS NOT excluded.body""",
                   ((lane, p, body) for p, body in rows.items()))
    manifest["syntax_hash"] = syntax_hash(rows)


def recover(root, output, project, lane):
    """Let SQLite roll back any hot journal. Do not rebuild pointers or create a run."""
    with connect(root, output, project, existing=True) as db:
        require(db.execute("PRAGMA quick_check").fetchall() == [("ok",)])
        heads = {}
        for (snapshot,) in db.execute("SELECT id FROM snapshots ORDER BY seq"):
            _, header = checked_header(db, snapshot)
            require(header["project"] == project and header["parent"] == heads.get(header["lane"]))
            heads[header["lane"]] = snapshot
        require(heads == dict(db.execute("SELECT lane,snapshot FROM active")))
        for active in heads.values():
            manifest = load_manifest(db, active, include_graph=True)
            validate_graph(manifest["graph"], manifest["files"])
        return dict(project=project, lane=lane, active=heads.get(lane), checked_lanes=len(heads),
                    checked_snapshots=db.execute("SELECT COUNT(*) FROM snapshots").fetchone()[0])


def save_run(db, run):
    db.execute("INSERT INTO runs VALUES (?,?)", (run["run"], canonical(run)))


def publish_pointer(db, lane, snapshot):
    db.execute("""INSERT INTO active VALUES (?,?)
                  ON CONFLICT(lane) DO UPDATE SET snapshot=excluded.snapshot""", (lane, snapshot))


def publish(db, run, manifest, graph, validate):
    """A failed transaction cannot advance the lane or publish an orphan snapshot."""
    validate()
    with db:
        require(db.in_transaction)
        if pointer(db, run["lane"]) != run["base"]:
            raise StoreError("BUSY")
        require(all(manifest[k] == run[k] for k in ("project", "lane", "run", "schema")))
        require(manifest["parent"] == run["base"] and run["snapshot"] is None)
        require(db.execute("SELECT project FROM identity").fetchone() == (run["project"],))
        if run["base"]:
            parent = load_manifest(db, run["base"])
            if (parent["project"], parent["lane"]) != (run["project"], run["lane"]):
                raise StoreError("INDEX_CORRUPT")
        seq = db.execute("SELECT COALESCE(MAX(seq),0)+1 FROM snapshots").fetchone()[0]
        snapshot = f"S{seq:03d}"
        completed = dict(run, snapshot=snapshot, active=snapshot, status="ok")
        metadata = dict(manifest, snapshot=snapshot, run_hash=digest(completed))
        validate_graph(graph, manifest["files"])
        for field, value in (("config_hash", metadata.pop("profile")),
                             ("manifest_hash", metadata.pop("files")), ("graph_hash", graph)):
            body = canonical(value)
            if sha256(body).hexdigest() != metadata[field]:
                raise StoreError("INDEX_CORRUPT")
            db.execute("INSERT INTO objects VALUES (?,?) ON CONFLICT(digest) DO NOTHING",
                       (metadata[field], body))
        db.execute("INSERT INTO snapshots VALUES (?,?,?,?)",
                   (seq, snapshot, canonical(metadata), digest(metadata)))
        save_run(db, completed)
        loaded = load_manifest(db, snapshot)
        if pointer(db, run["lane"]) != run["base"]:
            raise StoreError("BUSY")
        publish_pointer(db, run["lane"], snapshot)
        require(pointer(db, run["lane"]) == snapshot)
        validate()
    return completed, loaded
