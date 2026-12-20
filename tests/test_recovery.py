"""P3.1. Exercise real process boundaries on disposable local databases."""
from contextlib import closing, contextmanager
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills/read-codebase/scripts"
CLI = SCRIPTS / "read_codebase.py"
sys.path.insert(0, str(SCRIPTS))
import baseline
import snapshot_store as store


def crash_at(boundary, root, output, requested="read"):
    # This worker exits without closing SQLite. No failure switches in production.
    original = store.publish_pointer
    connect = store.connect

    @contextmanager
    def worker_connection(*args):
        with connect(*args) as db:
            if boundary == "hot":
                # Configure overflow before BEGIN. SQLite latches the spill
                # setting at transaction start. This worker owns the fixture.
                db.rollback()
                db.execute("PRAGMA cache_size=3")
                db.execute("PRAGMA cache_spill=ON")
                db.execute("BEGIN IMMEDIATE")
            yield db

    def interrupt(db, lane, snapshot):
        original(db, lane, snapshot)
        if boundary == "hot":
            # Force uncommitted pages to disk to exercise actual journal recovery.
            for i in range(40):
                db.execute("INSERT INTO objects VALUES (?,zeroblob(16384))", (f"temporary-{i}",))
        if boundary != "committed":
            os._exit(73)

    with patch.object(store, "connect", worker_connection), patch.object(store, "publish_pointer", interrupt):
        result = baseline.create(root, output, requested=requested, structural=True)
        if result["status"] == "ok" and boundary == "committed":
            os._exit(74)
    raise RuntimeError("worker did not reach checkpoint")


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory(dir=ROOT, prefix="recovery Ω ")
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name) / "sample"
        self.root.mkdir()
        self.output = self.root.parent / "external"
        self.source = self.root / "example.py"
        self.source.write_bytes(b"def first(): pass\n")
        self.project = store.project_id(self.root.resolve())
        self.db = self.output / self.project / "index.sqlite"

    def create(self, expected="ok"):
        r = baseline.create(self.root, self.output, requested="read", structural=True)
        self.assertEqual(r["status"], expected, r)
        return r

    def cli(self, *args, expected=0):
        cmd = [sys.executable, "-I", "-B", str(CLI), "--root", str(self.root), "--output", str(self.output)]
        proc = subprocess.run(cmd + list(args), cwd=self.root, capture_output=True, timeout=30)
        self.assertEqual(proc.returncode, expected, proc)
        self.assertFalse(proc.stderr)
        return json.loads(proc.stdout)

    def crash(self, boundary):
        result = subprocess.run([sys.executable, "-I", "-B", str(Path(__file__).resolve()), "--worker",
                                 boundary, str(self.root), str(self.output)],
                                cwd=self.root, capture_output=True, timeout=30)
        self.assertEqual(result.returncode, 74 if boundary == "committed" else 73, result)

    def contents(self):
        with closing(sqlite3.connect(self.db)) as db:
            self.assertEqual(db.execute("PRAGMA integrity_check").fetchall(), [("ok",)])
            return {name: db.execute(f"SELECT * FROM {name} ORDER BY rowid").fetchall()
                    for name in ("objects", "runs", "snapshots", "active")}

    def test_writer_reserved_before_capture_project_scoped(self):
        self.create()
        original = baseline.capture
        checked = []

        def verify(root, *args):
            if not checked:
                checked.append(True)
                rival = self.cli("--request", "/read", expected=1)
                self.assertEqual(rival["diagnostics"][0]["code"], "BUSY")
                self.assertIsNone(rival["data"])
                self.assertEqual(self.cli("--request", "/read-codebase status")["data"]["active"], "S001")
                other = self.root.parent / "other"
                other.mkdir()
                with patch.object(baseline, "capture", original):
                    self.assertEqual(baseline.create(other, self.output)["status"], "ok")
            return original(root, *args)

        with patch.object(baseline, "capture", verify):
            self.assertEqual(self.create()["data"]["manifest"]["snapshot"], "S002")
        self.assertEqual(len(self.contents()["runs"]), 2)

    def test_reader_sees_last_commit_during_staging(self):
        first = self.create()["data"]["graph"]
        self.source.write_bytes(b"def second(): pass\n")
        original = store.publish_pointer
        def inspect(db, lane, snapshot):
            original(db, lane, snapshot)
            self.assertEqual(store.pointer(db, lane), "S002")
            response = self.cli("--request", "/read-codebase graph export")
            self.assertEqual(response["data"]["graph"], first)
            self.assertEqual(response["data"]["snapshot"], "S001")
        with patch.object(store, "publish_pointer", inspect):
            self.assertEqual(self.create()["data"]["run"]["active"], "S002")

    def test_crash_before_commit_and_retry_preserves_content(self):
        self.create()
        before = self.contents()
        self.source.write_bytes(b"def next_version(): pass\n")
        self.crash("before")
        self.assertEqual(self.cli("--request", "/read-codebase status")["data"]["active"], "S001")
        self.assertEqual(self.contents(), before)
        data = self.create()["data"]
        self.assertEqual((data["manifest"]["parent"], data["run"]["active"]), ("S001", "S002"))
        self.assertEqual(len(self.contents()["objects"]), 5)
        self.assertEqual(self.source.read_bytes(), b"def next_version(): pass\n")

    def test_crash_during_first_publication(self):
        self.crash("before")
        self.assertEqual(self.cli("--request", "/read-codebase status")["data"]["health"], "empty")
        self.assertFalse(any(self.contents().values()))
        self.assertEqual(self.create()["data"]["run"]["snapshot"], "S001")

    def test_hot_journal_explicit_recovery_without_source_scan(self):
        self.create()
        before = self.contents()
        self.source.write_bytes(b"def temporary(): pass\n")
        self.crash("hot")
        journal = self.db.with_name("index.sqlite-journal")
        self.assertTrue(journal.is_file())
        self.assertNotEqual(journal.read_bytes()[:8], bytes(8))
        self.source.write_bytes(b"this syntax fails PRIVATE_SENTINEL")
        state = self.cli("--request", "/read-codebase status", expected=1)
        self.assertEqual(state["diagnostics"][0]["code"], "RECOVERY_REQUIRED")
        self.assertTrue(journal.exists())
        recovered = self.cli("--recover")
        self.assertEqual(recovered["operation"], "recover")
        self.assertEqual(recovered["data"]["active"], "S001")
        self.assertFalse(journal.exists())
        self.assertEqual(before, self.contents())
        self.cli("--recover")
        self.assertEqual(before, self.contents())
        self.assertNotIn("PRIVATE_SENTINEL", str(recovered))

    def test_next_writer_recovers_hot_journal_automatically(self):
        self.create()
        self.crash("hot")
        data = self.create()["data"]
        self.assertEqual((data["manifest"]["snapshot"], data["manifest"]["parent"]), ("S002", "S001"))
        counts = self.contents()
        self.assertEqual([len(counts[k]) for k in ("runs", "snapshots", "objects")], [2, 2, 3])

    def test_exit_after_commit_before_reply_keeps_version(self):
        self.create()
        self.crash("committed")
        status = self.cli("--request", "/read-codebase status")["data"]
        self.assertEqual((status["active"], status["last_status"]), ("S002", "ok"))
        self.assertEqual(len(self.contents()["snapshots"]), 2)

    def test_recover_never_initializes_or_bypasses_lock(self):
        result = self.cli("--recover", expected=1)
        self.assertEqual(result["diagnostics"][0]["code"], "NO_BASELINE")
        self.assertFalse(self.output.exists())
        self.create()
        with closing(sqlite3.connect(self.db)) as db:
            db.execute("BEGIN IMMEDIATE")
            self.assertEqual(self.cli("--recover", expected=1)["diagnostics"][0]["code"], "BUSY")
        for args in (["--check"], ["--request", "/read"], ["--recover"], ["--save-reports"]):
            self.cli("--recover", *args, expected=1)

    def test_dangling_staged_edge_rejected_even_with_matching_hash(self):
        self.create()
        before = self.contents()
        from structure import Structure
        original = Structure.finish
        def inject(analyzer):
            graph = original(analyzer)
            graph["edges"][0]["target"] = "absent"
            return graph
        with patch.object(Structure, "finish", inject):
            r = self.create("error")
        self.assertEqual(r["diagnostics"][0]["code"], "INDEX_CORRUPT")
        after = self.contents()
        for key in ("objects", "snapshots", "active"):
            self.assertEqual(before[key], after[key])
        self.assertEqual(json.loads(after["runs"][-1][1])["status"], "error")

    def test_corrupt_success_run_does_not_become_new_parent(self):
        self.create()
        self.create()
        with closing(sqlite3.connect(self.db)) as db, db:
            row, = db.execute("SELECT body FROM runs ORDER BY rowid DESC LIMIT 1").fetchone()
            run = json.loads(row)
            run["base"] = None
            db.execute("UPDATE runs SET body=? WHERE id=?", (store.canonical(run), run["run"]))
        self.assertEqual(self.create("error")["diagnostics"][0]["code"], "INDEX_CORRUPT")
        self.assertEqual(self.cli("--recover", expected=1)["diagnostics"][0]["code"], "INDEX_CORRUPT")
        self.assertEqual(self.contents()["active"], [("local", "S002")])

    def test_missing_pointer_is_corruption_not_fresh_lane(self):
        self.create()
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute("DELETE FROM active")
        self.assertEqual(self.create("error")["diagnostics"][0]["code"], "INDEX_CORRUPT")
        self.assertEqual(len(self.contents()["snapshots"]), 1)

    def test_legacy_header_without_run_checksum_remains_readable(self):
        original = self.create()["data"]
        with closing(sqlite3.connect(self.db)) as db, db:
            meta = json.loads(db.execute("SELECT metadata FROM snapshots").fetchone()[0])
            self.assertEqual(meta.pop("run_hash"), store.digest(original["run"]))
            db.execute("UPDATE snapshots SET metadata=?,checksum=?", (store.canonical(meta), store.digest(meta)))
        before = self.contents()
        self.assertEqual(self.cli("--recover")["data"]["checked_snapshots"], 1)
        self.assertEqual(before, self.contents())
        self.assertEqual(self.create()["data"]["manifest"]["parent"], "S001")
        old = self.cli("--request", "/read-codebase graph export --at S001")
        self.assertEqual(old["data"]["graph"], original["graph"])

    def test_future_header_rejected_before_interpreting_payload(self):
        self.create()
        with closing(sqlite3.connect(self.db)) as db, db:
            meta = {"schema": 2, "snapshot": "S001"}
            db.execute("UPDATE snapshots SET metadata=?,checksum=?", (store.canonical(meta), store.digest(meta)))
        before = self.contents()
        for args in (["--request", "/read-codebase graph"], ["--request", "/read-codebase status"], ["--recover"]):
            self.assertEqual(self.cli(*args, expected=1)["diagnostics"][0]["code"], "UNSUPPORTED_SCHEMA")
        self.assertEqual(before, self.contents())

    def test_run_checksum_rejects_changed_metrics(self):
        data = self.create()["data"]
        data["run"]["metrics"]["ms"] += 1
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute("UPDATE runs SET body=?", (store.canonical(data["run"]),))
        for args in (["--request", "/read-codebase status"], ["--recover"]):
            self.assertEqual(self.cli(*args, expected=1)["diagnostics"][0]["code"], "INDEX_CORRUPT")

    def test_reader_blocking_commit_keeps_previous_snapshot(self):
        self.create()
        before = self.contents()
        with store.readonly(self.root.resolve(), self.output.resolve(), self.project) as reader:
            self.assertEqual(store.pointer(reader, "local"), "S001")
            with patch.object(store, "publish_pointer", wraps=store.publish_pointer) as publish:
                result = self.create("error")
                publish.assert_called_once()
            self.assertEqual(result["diagnostics"][0]["code"], "BUSY")
            self.assertEqual(result["diagnostics"][1]["code"], "RUN_NOT_SAVED")
            self.assertIsNone(result["data"]["run"]["snapshot"])
            self.assertEqual(store.pointer(reader, "local"), "S001")
        self.assertEqual(self.contents(), before)
        self.assertEqual(self.create()["data"]["run"]["active"], "S002")

    def test_recover_refuses_linked_journal(self):
        self.create()
        before = self.source.read_bytes()
        trap = self.db.with_name("index.sqlite-journal")
        trap.hardlink_to(self.source)
        self.assertEqual(self.cli("--recover", expected=1)["diagnostics"][0]["code"], "UNSAFE_OUTPUT")
        self.assertEqual(self.source.read_bytes(), before)
        self.assertTrue(trap.exists())


if __name__ == "__main__":
    if sys.argv[1:2] == ["--worker"]:
        crash_at(*sys.argv[2:])
    else:
        unittest.main()
