"""P1.3: synthetic roots and external stores, no access to user projects."""
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills/read-codebase"
sys.path.insert(0, str(SKILL / "scripts"))
import baseline
import inventory
import snapshot_store as store


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                     separators=(",", ":")).encode()).hexdigest()


class BaselineTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="baseline ü ", dir=ROOT)
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.root = self.base / "source Ω"
        self.root.mkdir()
        self.out = self.base / "external data"
        self.source = self.root / "Écran.py"
        self.source.write_bytes(b"\xef\xbb\xbfprint(1)\r\n")

    def create(self, status="ok", root=None, output=None):
        result = baseline.create(root or self.root, output or self.out)
        self.assertEqual(result["status"], status, result)
        self.assertEqual(result["operation"], "baseline")
        return result

    def database(self):
        path, = self.out.glob("*/index.sqlite")
        return path

    def active(self):
        with closing(sqlite3.connect(self.database())) as db:
            return db.execute("SELECT lane,snapshot FROM active ORDER BY lane").fetchall()

    def test_raw_content_and_canonical_manifest(self):
        (self.root / "a.ts").write_bytes(b"")
        data = self.create()["data"]
        m = data["manifest"]
        self.assertEqual((m["lane"], m["git"], m["snapshot"], m["parent"]), ("local", None, "S001", None))
        self.assertEqual(data["run"]["run"], m["run"])
        self.assertEqual([f["path"] for f in m["files"]], ["a.ts", "Écran.py"])
        self.assertEqual(m["files"][1]["hash"], hashlib.sha256(self.source.read_bytes()).hexdigest())
        self.assertEqual(m["manifest_hash"], digest(m["files"]))
        self.assertEqual(m["config_hash"], digest(m["profile"]))
        self.assertEqual(m["graph_hash"], digest(dict(nodes=[], edges=[], evidence=[], unresolved=[])))
        with closing(sqlite3.connect(self.database())) as db:
            self.assertEqual(store.load_manifest(db, "S001"), m)

    def test_repeated_full_and_same_size_change(self):
        a = self.create()["data"]["manifest"]
        b = self.create()["data"]["manifest"]
        self.assertNotEqual(a["run"], b["run"])
        self.assertEqual(b["parent"], a["snapshot"])
        self.assertEqual((a["manifest_hash"], a["config_hash"]), (b["manifest_hash"], b["config_hash"]))
        with closing(sqlite3.connect(self.database())) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM objects").fetchone()[0], 3)
        times = self.source.stat()
        self.source.write_bytes(self.source.read_bytes().replace(b"1", b"2"))
        os.utime(self.source, ns=(times.st_atime_ns, times.st_mtime_ns))
        c = self.create()["data"]["manifest"]
        self.assertNotEqual(c["manifest_hash"], a["manifest_hash"])
        self.assertEqual(c["config_hash"], a["config_hash"])
        self.assertEqual(self.active(), [("local", "S003")])
        with closing(sqlite3.connect(self.database())) as db:
            self.assertEqual(store.load_manifest(db, "S001"), a)

    def test_ignore_profile_privacy_and_stability(self):
        marker = "SYNTHETIC_DO_NOT_PERSIST"
        (self.root / ".env").write_text(marker)
        (self.root / ".gitignore").write_text(marker + ".py\n")
        (self.root / (marker + ".py")).write_text(marker)
        self.source.write_text("# " + marker, encoding="utf-8")
        a = self.create()["data"]["manifest"]
        (self.root / ".gitignore").write_text(marker + ".py\n# comment\n")
        b = self.create()["data"]["manifest"]
        self.assertEqual(a["config_hash"], b["config_hash"])
        (self.root / ".read-codebaseignore").write_text("cache-temp/\n")
        c = self.create()["data"]["manifest"]
        self.assertEqual(a["manifest_hash"], c["manifest_hash"])
        self.assertNotEqual(a["config_hash"], c["config_hash"])
        self.assertNotIn(marker, json.dumps(c))
        self.assertNotIn(marker.encode(), self.database().read_bytes())

    def test_identity_not_basename_or_contents(self):
        twin = shutil.copytree(self.root, self.base / "other" / self.root.name)
        a = self.create()["data"]["manifest"]
        b = self.create(root=twin)["data"]["manifest"]
        c = self.create(root=self.root / ".." / self.root.name, output=self.base / "new")["data"]["manifest"]
        self.assertEqual(a["project"], c["project"])
        self.assertNotEqual(a["project"], b["project"])
        self.assertEqual(b["snapshot"], "S001")
        self.assertEqual(a["manifest_hash"], b["manifest_hash"])

    def test_git_branch_packed_refs_detached_and_local_edits(self):
        git = self.root / ".git"
        (git / "refs/heads").mkdir(parents=True)
        (git / "HEAD").write_text("ref: refs/heads/main\n")
        (git / "refs/heads/main").write_text("a" * 40 + "\n")
        a = self.create()["data"]["manifest"]
        self.assertEqual(a["git"]["branch"], "main")
        self.assertEqual(a["git"]["head"], "a" * 40)
        self.source.write_bytes(b"pass")
        (self.root / "new.py").write_bytes(b"pass")
        b = self.create()["data"]["manifest"]
        self.assertEqual(b["git"]["head"], a["git"]["head"])
        self.assertNotEqual(a["manifest_hash"], b["manifest_hash"])
        self.assertEqual(len(b["files"]), 2)
        (git / "HEAD").write_text("ref: refs/heads/topic/one\n")
        (git / "packed-refs").write_text("b" * 40 + " refs/heads/topic/one\n")
        c = self.create()["data"]["manifest"]
        self.assertEqual(c["git"]["head"], "b" * 40)
        self.assertIsNone(c["parent"])
        (git / "HEAD").write_text("b" * 40)
        d = self.create()["data"]["manifest"]
        self.assertIsNone(d["git"]["branch"])
        self.assertIsNone(d["parent"])
        self.assertEqual(d["manifest_hash"], c["manifest_hash"])
        (git / "HEAD").write_text("ref: refs/heads/main\n")
        e = self.create()["data"]["manifest"]
        self.assertEqual((e["snapshot"], e["parent"]), ("S005", "S002"))

    def test_partial_and_failure_keep_pointer(self):
        self.create()
        (self.root / "package.json").write_text("{")
        result = self.create("partial")
        self.assertIsNone(result["data"]["run"]["snapshot"])
        self.assertEqual(result["data"]["run"]["active"], "S001")
        (self.root / ".gitignore").write_bytes(b"\xff")
        self.create("error")
        self.assertEqual(self.active(), [("local", "S001")])
        with closing(sqlite3.connect(self.database())) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM snapshots").fetchone()[0], 1)
            attempts = [json.loads(row[0]) for row in db.execute("SELECT body FROM runs ORDER BY rowid")]
            self.assertEqual([r["status"] for r in attempts], ["ok", "partial", "error"])
            self.assertEqual(len({r["run"] for r in attempts}), 3)

    @unittest.skipUnless(shutil.which("git"), "Git not installed")
    def test_real_git_fixture_remains_unchanged(self):
        # Only the fixture builder runs Git, with external config and hooks disabled.
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
                   GIT_TERMINAL_PROMPT="0", GIT_OPTIONAL_LOCKS="0")

        def git(*args):
            return subprocess.run(["git", "-c", "user.name=Fixture", "-c", "user.email=test@example.invalid",
                                   "-c", "core.hooksPath=" + str(self.base / "empty-hooks"), *args],
                                  cwd=self.root, env=env, check=True, capture_output=True,
                                  timeout=15).stdout.decode().strip()

        git("init", "-q", "--template=", "-b", "main")
        git("add", "--", self.source.name)
        git("commit", "-qm", "Synthetic baseline")
        head = git("rev-parse", "HEAD")
        a = self.create()["data"]["manifest"]
        self.assertEqual(a["git"]["head"], head)
        self.source.write_bytes(b"print(3)")
        (self.root / "new.ts").write_bytes(b"const value = 1")

        def tree_state():
            return {p.relative_to(self.root): (p.stat().st_mtime_ns, hashlib.sha256(p.read_bytes()).digest())
                    for p in self.root.rglob("*") if p.is_file()}

        before = tree_state()
        with patch.object(subprocess, "Popen", side_effect=AssertionError("scanner ran a command")):
            b = self.create()["data"]["manifest"]
        self.assertEqual(before, tree_state())
        self.assertEqual(b["git"]["head"], head)
        self.assertNotEqual(a["manifest_hash"], b["manifest_hash"])
        self.assertEqual([f["path"] for f in b["files"]], ["new.ts", self.source.name])

    def test_busy_writer_and_stale_base(self):
        self.create()
        with closing(sqlite3.connect(self.database())) as other:
            other.execute("BEGIN IMMEDIATE")
            self.assertEqual(self.create("error")["diagnostics"][0]["code"], "BUSY")
        # P3.1 reserves the writer before capture. Simulate stale input at
        # publication separately from the real two-process contention test.
        self.create()
        original = store.publish
        def stale(db, run, manifest, graph, validate):
            return original(db, dict(run, base="S001"), manifest, graph, validate)
        with patch.object(store, "publish", stale):
            result = self.create("error")
        self.assertEqual(result["diagnostics"][0]["code"], "BUSY")
        self.assertEqual(self.active(), [("local", "S002")])

    def test_unstable_input_can_recover(self):
        original = baseline.capture
        def mutate_once(root):
            result = original(root)
            if self.source.read_bytes() != b"changed":
                self.source.write_bytes(b"changed")
            return result
        with patch.object(baseline, "capture", side_effect=mutate_once) as capture:
            manifest = self.create()["data"]["manifest"]
        self.assertEqual(capture.call_count, 4)
        self.assertEqual(manifest["files"][0]["hash"], hashlib.sha256(b"changed").hexdigest())
        self.assertEqual(manifest["snapshot"], "S001")

    def test_unstable_inputs_stop_after_retry(self):
        self.create()
        original = inventory.scan

        def changing(*args, **kwargs):
            result = original(*args, **kwargs)
            self.source.write_bytes(self.source.read_bytes() + b"\n")
            return result

        with patch.object(inventory, "scan", side_effect=changing) as calls:
            result = self.create("error")
        self.assertEqual(result["diagnostics"][0]["code"], "INPUT_UNSTABLE")
        self.assertEqual(calls.call_count, 4)
        self.assertEqual(self.active(), [("local", "S001")])

    def test_rollback_and_corruption(self):
        m = self.create()["data"]["manifest"]
        self.source.write_bytes(b"pass")
        with patch.object(store, "publish_pointer", side_effect=sqlite3.OperationalError("NO_LEAK")):
            result = self.create("error")
        self.assertNotIn("NO_LEAK", str(result))
        self.assertEqual(self.active(), [("local", "S001")])
        with closing(sqlite3.connect(self.database())) as db, db:
            self.assertEqual(db.execute("SELECT count(*) FROM snapshots").fetchone()[0], 1)
            db.execute("UPDATE objects SET body=? WHERE digest=?", (b"[]", m["manifest_hash"]))
        result = self.create("error")
        self.assertEqual(result["diagnostics"][0]["code"], "INDEX_CORRUPT")
        self.assertEqual(self.active(), [("local", "S001")])

    def test_external_store_rejects_hardlinks_and_subdirectories(self):
        self.create(output=self.root / "output", status="error")
        self.assertFalse((self.root / "output").exists())
        self.create()
        trap = self.database().with_name("index.sqlite-journal")
        trap.hardlink_to(self.source)
        before = self.source.read_bytes()
        self.create("error")
        self.assertEqual(self.source.read_bytes(), before)
        self.assertTrue(trap.exists())

    def test_installed_cli(self):
        copied = shutil.copytree(SKILL, self.base / "skill copy")
        command = [sys.executable, "-I", "-B", str(copied / "scripts/read_codebase.py"),
                   "--root", str(self.root)]
        def call(*args, code=0):
            proc = subprocess.run(command + list(args), cwd=self.root, capture_output=True, timeout=20)
            self.assertEqual(proc.returncode, code, proc)
            self.assertFalse(proc.stderr)
            return json.loads(proc.stdout)
        before = self.source.read_bytes()
        call("--inventory")
        call("--check", "--request", "/read", "--output", self.out)
        call("--baseline", "--check", "--output", self.out, code=1)
        call("--baseline", "--output", self.root, code=1)
        self.assertFalse(self.out.exists())
        result = call("--baseline", "--output", self.out)
        self.assertEqual(result["data"]["manifest"]["snapshot"], "S001")
        self.assertEqual(self.source.read_bytes(), before)
        self.assertEqual(list(self.root.iterdir()), [self.source])

    def test_linked_project_directory_is_rejected(self):
        self.out.mkdir()
        link = self.out / store.project_id(self.root.resolve())
        if os.name == "nt":
            subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
                            "New-Item -ItemType Junction -Path $env:TEST_LINK -Target $env:TEST_TARGET | Out-Null"],
                           env=dict(os.environ, TEST_LINK=str(link), TEST_TARGET=str(self.root)),
                           check=True, timeout=15)
            self.assertTrue(link.is_junction())
        else:
            link.symlink_to(self.root, target_is_directory=True)
        result = self.create("error")
        self.assertEqual(result["diagnostics"][0]["code"], "UNSAFE_OUTPUT")
        self.assertEqual(list(self.root.iterdir()), [self.source])


if __name__ == "__main__":
    unittest.main()
