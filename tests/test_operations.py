"""P1.4 command behavior in an isolated installation, with synthetic inputs."""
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

ROOT = Path(__file__).resolve().parents[1]


def state(folder):
    return {p.relative_to(folder): (hashlib.sha256(p.read_bytes()).digest(), p.stat().st_mtime_ns)
            for p in folder.rglob("*") if p.is_file()}


class OperationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(dir=ROOT, prefix="operation Ω ")
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        skill = shutil.copytree(ROOT / "skills/read-codebase", self.base / "copy")
        self.target = self.base / "input"
        self.target.mkdir()
        self.output = self.base / "external #1"
        self.cli = skill / "scripts/read_codebase.py"
        self.cmd = [sys.executable, "-I", "-B", str(self.cli), "--root", str(self.target),
                    "--output", str(self.output)]
        (self.target / "main.py").write_text("print('SYNTHETIC_PRIVATE')", encoding="utf8")
        (self.target / ".env").write_text("SYNTHETIC_PRIVATE")
        (self.target / "package.json").write_text('{"dependencies":{"react":"SYNTHETIC_PRIVATE"}}')

    def call(self, action, *args, code=0):
        request = action if action.startswith(("$", "/")) else "/read-codebase " + action
        before = state(self.target)
        proc = subprocess.run(self.cmd + ["--request", request, *args], capture_output=True,
                              cwd=self.target, timeout=20)
        self.assertEqual(proc.returncode, code, proc)
        self.assertFalse(proc.stderr)
        self.assertEqual(state(self.target), before)
        self.assertNotIn(b"SYNTHETIC_PRIVATE", proc.stdout)
        if "markdown" in args:
            return proc.stdout.decode("utf8")
        response = json.loads(proc.stdout)
        self.assertEqual(response["status"], {0:"ok", 1:"error", 2:"partial"}[code])
        return response

    def test_empty_preview_and_status_create_nothing(self):
        status = self.call("status")["data"]
        self.assertEqual(status["health"], "empty")
        for key in ("active", "last_run", "last_ms", "scope"):
            self.assertIsNone(status[key])
        self.assertEqual(status["freshness"], "unchecked")
        quick = self.call("quick")["data"]
        self.assertEqual(quick["run"]["actual"], "preview")
        self.assertIsNone(quick["run"]["snapshot"])
        self.assertFalse(quick["complete"])
        self.assertEqual(quick["stack"][0]["name"], "React")
        self.assertIn("limits", quick)
        self.assertFalse(self.output.exists())

    def test_readonly_source_and_write_audit(self):
        program = """
import os, pathlib, runpy, sys
target = pathlib.Path(sys.argv[2]).resolve()
def watch(event, args):
    if event == 'open' and not args[2] & (os.O_WRONLY|os.O_RDWR|os.O_APPEND|os.O_CREAT|os.O_TRUNC):
        return
    if event in {'open','os.mkdir','os.remove','os.rmdir','os.link','os.rename','os.chmod','os.symlink',
                 'sqlite3.connect'}:
        for arg in args[:2] if event in {'os.link','os.rename','os.symlink'} else args[:1]:
            if isinstance(arg, (str, bytes)) and pathlib.Path(os.fsdecode(arg)).resolve().is_relative_to(target):
                raise AssertionError('target write attempted')
sys.addaudithook(watch)
sys.argv = [sys.argv[1], '--root', str(target), '--output', sys.argv[3], '--request', '/read', '--save-reports']
runpy.run_path(sys.argv[0], run_name='__main__')
"""
        before = state(self.target)
        try:
            for path in self.target.iterdir():
                path.chmod(0o444)
            if os.name != "nt":
                self.target.chmod(0o555)
            result = subprocess.run([sys.executable, "-B", "-I", "-c", program, self.cli,
                                     self.target, self.output], capture_output=True, timeout=20)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout)["data"]["run"]["snapshot"], "S001")
            self.assertEqual(state(self.target), before)
        finally:
            self.target.chmod(0o755)
            for path in self.target.iterdir():
                path.chmod(0o644)

    def test_persistent_read_and_lane_status(self):
        first = self.call("/read")["data"]
        second = self.call("$read-codebase", "--format", "json")["data"]
        self.assertEqual(first["run"]["requested"], "read")
        self.assertEqual(first["summary"], "baseline")
        self.assertEqual(second["summary"], "unchanged")
        self.assertEqual(second["changes"], {"added": 0, "modified": 0, "removed": 0})
        self.assertEqual(second["manifest"]["parent"], "S001")
        self.assertEqual(second["manifest"]["manifest_hash"], first["manifest"]["manifest_hash"])
        self.assertIn("limitations", second)
        before = state(self.output)
        (self.target / "added.ts").write_text("const i = 42")
        preview = self.call("quick")["data"]
        self.assertEqual(preview["run"]["base"], "S002")
        self.assertEqual(preview["run"]["active"], "S002")
        self.assertEqual(preview["coverage"]["parsed"], 3)
        self.assertNotIn("manifest", preview)
        status = self.call("status")["data"]
        self.assertEqual(status["active"], "S002")
        self.assertEqual(status["last_run"], second["run"]["run"])
        self.assertEqual(status["last_ms"], second["run"]["metrics"]["ms"])
        self.assertEqual(status["health"], "ok")
        self.assertEqual(status["freshness"], "unchecked")
        self.assertEqual(status["coverage"]["parsed"], 2)
        self.assertEqual(before, state(self.output))
        changed = self.call("read")["data"]
        self.assertNotEqual(changed["manifest"]["manifest_hash"], first["manifest"]["manifest_hash"])
        self.assertEqual(changed["changes"], {"added": 1, "modified": 0, "removed": 0})
        (self.target / ".gitignore").write_text("added.ts\n")
        scoped = self.call("read")["data"]
        self.assertEqual(scoped["summary"], "profile_changed")
        self.assertIsNone(scoped["changes"])

    def test_quick_is_bounded_and_excludes_ignored(self):
        (self.target / ".gitignore").write_text("ignore*.ts\n")
        for n in range(100):
            (self.target / f"unit{n}.py").write_text("pass")
        (self.target / "ignore.ts").write_text("SYNTHETIC_PRIVATE")
        deep = self.target / "a/b/c"
        deep.mkdir(parents=True)
        (deep / "deep.go").write_text("package demo")
        result = self.call("quick")["data"]
        self.assertEqual(result["coverage"]["parsed"], result["limits"]["files"])
        self.assertIn("files", result["truncated"])
        self.assertNotIn("Go", result["languages"])
        self.assertNotIn("TypeScript", result["languages"])
        self.assertEqual(result["stack"][0]["name"], "React")
        full = self.call("read")["data"]
        self.assertEqual(full["coverage"]["parsed"], 103)
        self.assertEqual(full["languages"]["Go"], 1)

    def test_depth_limit_and_markdown_preview(self):
        deep = self.target / "a/b/c"
        deep.mkdir(parents=True)
        (deep / "ignored.py").write_text("pass")
        preview = self.call("quick")["data"]
        self.assertIn("depth", preview["truncated"])
        self.assertEqual(preview["coverage"]["parsed"], 2)
        md = self.call("quick", "--format", "markdown")
        self.assertIn("preview", md)
        self.assertIn("depth", md)
        self.assertIn("React", md)
        self.assertFalse(self.output.exists())

    def test_failed_read_and_quick_do_not_advance(self):
        self.call("read")
        (self.target / "package.json").write_text("{")
        partial = self.call("read", code=2)
        self.assertEqual(partial["operation"], "read")
        self.assertIsNone(partial["data"]["run"]["snapshot"])
        self.assertIn("invalid_manifest", partial["data"]["issues"])
        self.call("quick", code=2)
        status = self.call("status")["data"]
        self.assertEqual(status["active"], "S001")
        self.assertEqual(status["last_status"], "partial")
        self.assertEqual(status["last_run"], partial["data"]["run"]["run"])
        (self.target / ".gitignore").write_bytes(b"\xff")
        failed = self.call("read", code=1)
        self.assertEqual(failed["operation"], "read")
        self.assertEqual(failed["data"]["run"]["active"], "S001")
        self.assertIn("INVENTORY_UNAVAILABLE", self.call("quick", "--format", "markdown", code=1))
        status = self.call("status")["data"]
        self.assertEqual(status["last_status"], "error")
        self.assertEqual(status["freshness"], "unknown")
        self.assertEqual(status["active"], "S001")

    def test_status_respects_lanes_and_legacy_baseline(self):
        git = self.target / ".git"
        git.mkdir()
        head = git / "HEAD"
        head.write_text("ref: refs/heads/main\n")
        subprocess.run(self.cmd + ["--baseline"], capture_output=True, check=True, timeout=20)
        before = state(self.output)
        head.write_text("ref: refs/heads/other\n")
        other = self.call("status")["data"]
        self.assertIsNone(other["last_run"])
        self.assertIsNone(other["active"])
        head.write_text("ref: refs/heads/main\n")
        self.assertIn("S001", self.call("status", "--format", "markdown"))
        self.assertEqual(before, state(self.output))

    def test_corrupt_index_is_never_repaired_by_query(self):
        self.call("read")
        path, = self.output.glob("*/index.sqlite")
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("UPDATE objects SET body=?", (b"damaged",))
        before = state(self.output)
        reply = self.call("status", code=1)
        self.assertEqual(reply["diagnostics"][0]["code"], "INDEX_CORRUPT")
        self.assertIsNone(reply["data"])
        self.assertEqual(before, state(self.output))

    def test_markdown_and_saved_reports(self):
        sub = self.target / "![x](demo)"
        sub.mkdir()
        (sub / "requirements.txt").write_text("fastapi")
        md = self.call("read", "--format", "markdown", "--save-reports")
        path, = self.output.glob("*/reports/S001")
        self.assertEqual((path / "INDEX.md").read_text(encoding="utf8"), md)
        raw = (path / "report.json").read_bytes()
        self.assertNotIn(b"SYNTHETIC_PRIVATE", raw)
        saved = json.loads(raw)
        self.assertEqual(saved["data"]["manifest"]["snapshot"], "S001")
        self.assertIn(saved["data"]["manifest"]["manifest_hash"], md)
        self.assertIn("inventory only", md.casefold())
        self.assertIn("no ast", md.casefold())
        for text in ("S001", "FastAPI", "React", "Python"):
            self.assertIn(text, md)
        self.assertNotIn("![x](demo)", md)
        self.call("read", "--save-reports")
        self.assertEqual((path / "report.json").read_bytes(), raw)
        self.assertTrue((path.parent / "S002" / "report.json").is_file())

    def test_export_failure_does_not_hide_committed_snapshot(self):
        self.call("read")
        project, = self.output.iterdir()
        (project / "reports").write_text("do not replace")
        result = self.call("read", "--save-reports", code=2)
        self.assertEqual(result["data"]["run"]["status"], "ok")
        self.assertEqual(result["diagnostics"][0]["code"], "REPORT_NOT_SAVED")
        self.assertEqual(self.call("status")["data"]["active"], "S002")
        self.assertEqual((project / "reports").read_text(), "do not replace")

    def test_invalid_flags_before_side_effects(self):
        for action, args in (("status", ["--save-reports"]), ("quick", ["--save-reports"]),
                             ("read", ["--format", "html"]), ("read", ["--check", "--save-reports"]),
                             ("read", ["--format", "json", "--format", "json"])):
            self.call(action, *args, code=1)
        self.assertFalse(self.output.exists())

    def test_report_link_to_target_is_refused(self):
        self.call("read")
        project, = self.output.iterdir()
        link = project / "reports"
        if os.name == "nt":
            subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
                            "New-Item -ItemType Junction -Path $env:TEST_LINK -Target $env:TEST_TARGET | Out-Null"],
                           env=dict(os.environ, TEST_LINK=str(link), TEST_TARGET=str(self.target)),
                           check=True, timeout=15)
            self.assertTrue(link.is_junction())
        else:
            link.symlink_to(self.target, target_is_directory=True)
        result = self.call("read", "--save-reports", code=2)
        self.assertEqual(result["diagnostics"][0]["code"], "REPORT_NOT_SAVED")
        self.assertFalse((self.target / "S002").exists())

    def test_preview_directory_limit(self):
        for index in range(40):
            (self.target / str(index)).mkdir()
        data = self.call("quick")["data"]
        self.assertIn("directories", data["truncated"])
        self.assertEqual(data["pruned"]["preview_directories"], 41 - data["limits"]["directories"])


if __name__ == "__main__":
    unittest.main()
