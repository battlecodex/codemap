"""P3.5. Exercise faults only inside disposable synthetic projects and indexes."""
from contextlib import closing, nullcontext
import errno
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "skills/read-codebase/scripts"))
import baseline
import history
import inventory
import snapshot_store as store
from equivalence import state
from ticket_fixture import ticket_sources
from test_structural import TS


class ResilienceTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory(dir=ROOT, prefix="resilience Ω ")
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.root = self.base / "input"
        self.root.mkdir()
        self.out = self.base / "external"
        self.db = self.out / store.project_id(self.root) / "index.sqlite"
        self.src = self.root / "main.py"

    def scan(self, action="update", status="ok", *, root=None, mutable=False, structural=None):
        root = root or self.root
        before = None if mutable else state(root)
        response = baseline.create(root, self.out, requested=action,
                                   structural=True if action == "read" else structural)
        if not mutable:
            self.assertEqual(state(root), before)
        self.assertEqual(response["status"], status, response["diagnostics"])
        return response

    def start(self):
        self.src.write_bytes(b"def before(): pass\n")
        return self.scan("read")["data"]

    def query(self, action, *ids, root=None):
        response = history.execute(action, root or self.root, self.out, ids)
        self.assertEqual(response["status"], "ok", response["diagnostics"])
        return response["data"]

    def committed(self):
        # A failed attempt can add a run. No other committed state may change.
        with closing(sqlite3.connect(self.db.as_uri() + "?mode=ro", uri=True)) as db:
            self.assertEqual(db.execute("PRAGMA integrity_check").fetchall(), [("ok",)])
            data = {t: db.execute(f"SELECT * FROM {t} ORDER BY rowid").fetchall()
                    for t in ("objects", "active", "snapshots", "syntax_cache")}
            data["runs"] = [r for r in db.execute("SELECT * FROM runs ORDER BY rowid")
                            if json.loads(r[1])["status"] == "ok"]
            return data

    def failed(self, response, code, previous):
        self.assertEqual(response["diagnostics"][0]["code"], code)
        run = response["data"]["run"]
        self.assertEqual((run["active"], run["snapshot"]), ("S001", None))
        self.assertNotIn("comparison", run)
        self.assertNotIn("delta", response["data"])
        self.assertEqual(self.committed(), previous)
        self.assertEqual([v["snapshot"] for v in self.query("history")["versions"]], ["S001"])

    def retry(self):
        data = self.scan()["data"]
        self.assertEqual((data["manifest"]["parent"], data["manifest"]["snapshot"]), ("S001", "S002"))
        self.assertEqual(baseline.recover(self.root, self.out)["data"]["active"], "S002")
        self.assertEqual(self.query("show", "S002")["graph"], data["graph"])
        return data

    def tickets(self, stage):
        for name, text in ticket_sources(stage).items():
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            if not path.exists() or path.read_bytes() != text.encode():
                path.write_bytes(text.encode())

    def test_os_storage_error_mapping(self):
        self.assertEqual(baseline.error_code(OSError(errno.ENOSPC, "no space")), "STORAGE_FULL")
        self.assertEqual(baseline.error_code(PermissionError(errno.EACCES, "denied")), "STORAGE_ERROR")

    def test_sqlite_full_during_publication(self):
        original = self.start()
        previous = self.committed()
        self.src.write_bytes(b"".join(f"def item{i}(): pass\n".encode() for i in range(200)))
        publish = store.publish
        errors = []

        def bounded(db, *args):
            # Cache changes are staged already. Deny further database growth on
            # this connection only, then let the real graph insert exhaust it.
            pages = db.execute("PRAGMA page_count").fetchone()[0]
            self.assertEqual(db.execute(f"PRAGMA max_page_count={pages}").fetchone()[0], pages)
            try:
                return publish(db, *args)
            except sqlite3.Error as exc:
                errors.append(exc.sqlite_errorcode)
                raise

        with patch.object(store, "publish", bounded):
            result = self.scan(status="error")
        self.assertEqual(errors, [sqlite3.SQLITE_FULL])
        self.failed(result, "STORAGE_FULL", previous)
        self.assertEqual(self.query("show", "S001")["graph"], original["graph"])
        self.assertEqual(len(self.retry()["graph"]["nodes"]), 201)

    def test_branch_change_after_pointer_staging(self):
        head = self.root / ".git/HEAD"
        head.parent.mkdir()
        head.write_bytes(b"ref: refs/heads/main\n")
        self.start()
        previous = self.committed()
        self.src.write_bytes(b"def after(): pass\n")
        switch = store.publish_pointer

        def staged(db, lane, snapshot):
            switch(db, lane, snapshot)
            self.assertEqual(store.pointer(db, lane), "S002")
            head.write_bytes(b"ref: refs/heads/other\n")

        with patch.object(store, "publish_pointer", staged):
            result = self.scan(status="error", mutable=True)
        self.failed(result, "INPUT_UNSTABLE", previous)
        self.assertIsNone(self.query("history")["active"])
        head.write_bytes(b"ref: refs/heads/main\n")
        self.assertEqual(self.retry()["manifest"]["lane"], "branch/main")

    @unittest.skipUnless(TS, "needs TypeScript parser")
    def test_h08_process_exit_after_staging_ticket_update(self):
        self.tickets("A")
        a = self.scan("read")["data"]
        previous = self.committed()
        self.tickets("B")
        inputs = state(self.root)
        child = subprocess.run([sys.executable, "-I", "-B", str(ROOT / "tests/test_recovery.py"),
                                "--worker", "before", str(self.root), str(self.out), "update"],
                               cwd=self.root, timeout=45, capture_output=True)
        self.assertEqual(child.returncode, 73, child.stderr)
        self.assertEqual(state(self.root), inputs)
        self.assertEqual(self.query("history")["active"], "S001")
        self.assertEqual(self.committed(), previous)
        self.assertEqual(self.query("show", "S001")["graph"], a["graph"])
        b = self.retry()
        self.assertEqual(b["run"]["actual"], "incremental")
        self.assertEqual(b["run"]["metrics"]["parsed"], 2)
        self.assertEqual(len(self.query("history")["versions"]), 2)

    def test_competing_update_inside_writer_and_reader_snapshot(self):
        a = self.start()
        self.src.write_bytes(b"def after(): pass\n")
        publish = store.publish_pointer

        def staged(db, lane, snapshot):
            publish(db, lane, snapshot)
            self.assertEqual(store.pointer(db, lane), "S002")
            rival = subprocess.run([sys.executable, "-I", "-B",
                                    str(ROOT / "skills/read-codebase/scripts/read_codebase.py"),
                                    "--root", str(self.root), "--output", str(self.out), "--request", "/update"],
                                   cwd=self.root, timeout=30, capture_output=True)
            self.assertEqual(rival.returncode, 1, rival.stderr)
            response = json.loads(rival.stdout)
            self.assertEqual(response["diagnostics"][0]["code"], "BUSY")
            self.assertIsNone(response["data"])
            self.assertEqual(self.query("history")["active"], "S001")
            self.assertEqual(self.query("show", "S001")["graph"], a["graph"])

        with patch.object(store, "publish_pointer", staged):
            self.assertEqual(self.scan()["data"]["run"]["snapshot"], "S002")
        self.assertEqual([v["snapshot"] for v in self.query("history")["versions"]], ["S001", "S002"])
        self.assertEqual(self.scan()["data"]["run"]["actual"], "reuse")

    def test_corrupt_cache_then_failed_rebuild_then_retry(self):
        a = self.start()
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute("UPDATE syntax_cache SET body=?", (b"damaged",))
        before = self.committed()
        self.src.write_bytes(b"def incomplete(")
        self.failed(self.scan(status="partial"), "PARSE_ERROR", before)
        self.assertEqual(self.query("show", "S001")["graph"], a["graph"])
        self.src.write_bytes(b"def fixed(): pass\n")
        b = self.retry()
        self.assertEqual((b["run"]["actual"], b["run"]["reason"]), ("full", "CACHE_INVALID"))
        self.assertEqual(self.scan()["data"]["run"]["actual"], "reuse")
        self.assertEqual(self.query("show", "S001")["graph"], a["graph"])

    def test_file_changing_across_passes_discards_partial_cache(self):
        self.start()
        previous = self.committed()
        capture = baseline.capture
        passes = []

        def change(*args):
            result = capture(*args)
            passes.append(len(args))
            if len(args) == 1:
                self.src.write_bytes(f"def edit{len(passes)}(): pass\n".encode())
            return result

        with patch.object(baseline, "capture", change):
            self.failed(self.scan(status="error", mutable=True), "INPUT_UNSTABLE", previous)
        self.assertEqual(passes, [1, 2, 1, 2])
        b = self.retry()
        self.assertEqual([n["name"] for n in b["graph"]["nodes"] if n["kind"] == "function"], ["edit3"])

    def test_transient_change_restarts_update_from_first_pass(self):
        self.start()
        capture = baseline.capture
        count = 0

        def change(*args):
            nonlocal count
            result = capture(*args)
            count += 1
            if count == 1:
                self.src.write_bytes(b"def latest(): pass\n")
            return result

        with patch.object(baseline, "capture", change):
            b = self.scan(mutable=True)["data"]
        self.assertEqual(count, 4)
        self.assertEqual((b["run"]["actual"], b["run"]["snapshot"]), ("incremental", "S002"))
        self.assertIn("latest", [n["name"] for n in b["graph"]["nodes"]])
        self.assertEqual(len(self.query("history")["versions"]), 2)

    def test_twin_projects_and_history_after_deletion(self):
        a = self.start()
        twin = shutil.copytree(self.root, self.base / "other" / self.root.name)
        b = self.scan("read", root=twin)["data"]
        self.assertNotEqual(a["run"]["project"], b["run"]["project"])
        self.assertEqual(a["graph"], b["graph"])
        self.src.unlink()
        after = self.retry()
        self.assertFalse(after["graph"]["nodes"])
        self.assertEqual(after["delta"]["removed"], ["main.py"])
        self.assertEqual(self.query("show", "S001")["graph"], a["graph"])
        self.assertEqual(self.query("show", "S001")["active"], "S002")
        self.assertEqual(self.query("history", root=twin)["active"], "S001")
        self.assertEqual(self.scan(root=twin)["data"]["run"]["actual"], "reuse")
        self.assertEqual(self.query("show", "S002", root=twin)["graph"], b["graph"])
        self.assertFalse(self.query("show", "S002")["graph"]["nodes"])

    def test_h10_denied_file_keeps_previous_snapshot(self):
        self.src.write_bytes(b"from store import fetch\nfetch()\n")
        source = self.root / "store.py"
        source.write_bytes(b"def fetch(): pass\n")
        self.scan("read")
        before = self.committed()
        read_bytes = inventory.read_bytes

        def deny(path, *args, **kwargs):
            if path == source:
                raise PermissionError(errno.EACCES, "synthetic denial")
            return read_bytes(path, *args, **kwargs)

        # Unprivileged Linux exercises real permissions. Use the same exception
        # at the scanner boundary where the OS cannot deny reads via chmod.
        inputs = state(self.root)
        real = os.name == "posix" and os.geteuid() != 0
        if real:
            source.chmod(0)
        try:
            with nullcontext() if real else patch.object(inventory, "read_bytes", deny):
                result = self.scan(status="partial", mutable=real)
        finally:
            if real:
                source.chmod(0o600)
        self.assertEqual(state(self.root), inputs)
        self.failed(result, "INCOMPLETE_INVENTORY", before)
        self.assertEqual(result["data"]["coverage"]["failed"], 1)
        self.assertEqual(self.retry()["run"]["actual"], "reuse")

    def test_h07_profile_only_change_keeps_architecture_unknown(self):
        from structure import Structure
        a = self.start()
        profile = Structure.profile

        def upgrade(*args):
            current = profile(*args)
            current["resolver"]["version"] = "fixture-next"
            return current

        with patch.object(Structure, "profile", upgrade):
            b = self.retry()
        self.assertEqual((b["run"]["actual"], b["run"]["reason"]), ("full", "PROFILE_CHANGED"))
        self.assertEqual(a["manifest"]["manifest_hash"], b["manifest"]["manifest_hash"])
        response = history.execute("diff", self.root, self.out, ["S001", "S002"])
        self.assertEqual(response["status"], "partial")
        self.assertEqual(response["data"]["reasons"], ["RESOLVER_CHANGED"])
        self.assertEqual(response["data"]["files"], [])
        self.assertIsNone(response["data"]["architecture"])
        self.assertIsNone(response["data"]["structure"])

    @unittest.skipUnless(TS and shutil.which("git"), "needs Git and TypeScript parser")
    def test_h09_real_git_uncommitted_untracked_and_branch_roundtrip(self):
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
                   GIT_TERMINAL_PROMPT="0", GIT_OPTIONAL_LOCKS="0")

        def git(*args):
            return subprocess.run(["git", "-c", "user.name=Fixture", "-c", "user.email=test@example.invalid",
                                   "-c", "core.hooksPath=" + str(self.base / "empty-hooks"),
                                   "-c", "core.autocrlf=false", *args],
                                  cwd=self.root, env=env, check=True, capture_output=True,
                                  timeout=30).stdout.decode().strip()

        self.tickets("A")
        git("init", "-q", "--template=", "-b", "main")
        git("add", "--", "service", "web")
        git("commit", "-qm", "Fixture A")
        first = git("rev-parse", "HEAD")
        a = self.scan("read")["data"]
        self.tickets("B")
        self.assertIn("?? service/policy.py", git("status", "--porcelain"))
        b = self.scan()["data"]
        self.assertEqual(b["manifest"]["git"]["head"], first)
        self.assertEqual(b["delta"]["added"], ["service/policy.py"])
        self.assertEqual(b["delta"]["modified"], ["service/routes.py"])
        git("add", "--", "service")
        git("commit", "-qm", "Fixture B")
        git("switch", "-qc", "other", first)
        other = self.scan(structural=True)["data"]
        self.assertEqual(other["run"]["reason"], "NO_BASELINE")
        self.assertEqual(other["manifest"]["lane"], "branch/other")
        self.assertIsNone(other["manifest"]["parent"])
        self.assertEqual(other["graph"], a["graph"])
        git("switch", "-q", "main")
        self.assertEqual(self.query("history")["active"], "S002")
        back = self.scan()["data"]
        self.assertEqual((back["run"]["actual"], back["manifest"]["parent"]), ("reuse", "S002"))
        self.assertEqual(back["graph"], b["graph"])
        self.assertEqual(back["run"]["project"], a["run"]["project"])
        self.assertEqual(back["manifest"]["git"]["head"], git("rev-parse", "HEAD"))
        self.assertEqual([v["parent"] for v in self.query("history")["versions"]], [None, "S001", None, "S002"])
        self.assertFalse(git("status", "--porcelain"))


if __name__ == "__main__":
    unittest.main()
