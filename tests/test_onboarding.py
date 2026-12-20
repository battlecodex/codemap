"""Independent CLI sessions reopening one external store. No project runtime is started."""
from contextlib import closing
import json
import shutil
import sqlite3
import subprocess
import unittest

from layers_fixture import application
from test_operations import state
from test_structural import StructuralFixture, TS, SKILL
from ticket_fixture import ticket_sources


class OnboardingTests(StructuralFixture):
    def new_agent(self):
        copy = shutil.copytree(SKILL, self.target.parent / "other agent")
        self.cmd[-5] = str(copy / "scripts/read_codebase.py")

    def query(self, action="index", status=0, code=None):
        before = state(self.target), state(self.output)
        result = self.invoke("--request", "/read-codebase " + action, expected=status, no_site=True)
        self.assertEqual(before, (state(self.target), state(self.output)))
        if code:
            self.assertIn(code, [d["code"] for d in result["diagnostics"]])
        if action.startswith("index"):
            self.assertEqual(result["operation"], "index")
        return result["data"]

    def seed(self):
        self.put("app.py", "from service import run\ndef root(): return run()\n")
        self.put("service.py", "from store import load\ndef run(): return load()\n")
        self.put("store.py", "def load(): return 1\n")
        return self.read("--save-reports")["data"]

    def test_reopen_without_export_or_baseline(self):
        self.query(status=1, code="NO_BASELINE")
        self.assertFalse(self.output.exists())
        self.put("a.py", "def test(): pass\n")
        self.invoke("--request", "/read")
        self.new_agent()
        d = self.query("index --at S001")
        self.assertEqual(d["depth"], "inventory")
        self.assertTrue(d["reusable"])
        self.assertFalse(d["summary"]["declarations"])
        self.assertFalse(list(self.output.rglob("INDEX.md")))
        self.query("index --at S002", 1, "SNAPSHOT_NOT_FOUND")
        for flag in (["--profile", "inventory"], ["--save-reports"], ["--save-viewer"], ["--save-graph"]):
            self.invoke("--request", "/read-codebase index", *flag, expected=1)

    def test_transitive_invalidation_history_and_reuse(self):
        self.seed()
        before = state(next(self.output.glob("*/reports/S001")))
        self.new_agent()
        original = self.query()
        self.assertTrue(original["reusable"])
        self.put("store.py", "def load(): return 2\n")
        changed = self.query(status=2, code="STALE_EVIDENCE")
        self.assertFalse(changed["reusable"])
        self.assertIsNone(changed["summary"])
        self.assertEqual(changed["dependents"], ["app.py", "service.py"])
        self.invoke("--request", "/update", "--save-reports")
        current = self.query()
        self.assertEqual(current["parent"], "S001")
        self.assertNotEqual(current["summary_key"], original["summary_key"])
        self.assertTrue(current["reusable"])
        self.assertIsNone(self.query("index --at S001", 2)["summary"])
        self.assertEqual(self.query('ask "Who calls load?" --at S001')["snapshot"], "S001")
        self.invoke("--request", "/update")
        same = self.query()
        self.assertEqual(same["snapshot"], "S003")
        self.assertEqual(same["summary_key"], current["summary_key"])
        self.assertTrue(self.query("index --at S002")["reusable"])
        self.assertEqual(before, state(next(self.output.glob("*/reports/S001"))))

    def test_changed_scope_and_missing_source(self):
        self.seed()
        self.put(".gitignore", "unknown.py\n")
        self.assertFalse(self.query(status=2)["reusable"])
        (self.target / "store.py").unlink()
        self.assertIsNone(self.query(status=2)["summary"])
        self.put("package.json", "{")
        self.assertEqual(self.query(status=2)["freshness"], "unknown")

    def test_profile_superseded_even_when_files_match(self):
        self.seed()
        self.invoke("--request", "/read-codebase deep")
        self.assertFalse(self.query("index --at S001", 2, "DIFFERENT_ACTIVE_INPUTS")["reusable"])

    def test_do_not_trust_markdown_or_json(self):
        self.seed()
        folder = next(self.output.glob("*/reports/S001"))
        for name in ("INDEX.md", "report.json"):
            (folder / name).write_bytes(b"PRIVATE_SENTINEL")
        self.new_agent()
        self.assertTrue(self.query()["reusable"])
        with closing(sqlite3.connect(next(self.output.glob("*/index.sqlite")))) as db, db:
            db.execute("UPDATE objects SET body=?", (b"PRIVATE_SENTINEL",))
        self.assertIsNone(self.query(status=1, code="INDEX_CORRUPT"))

    def test_bounded_index_and_proof_locations(self):
        self.put("large.py", "".join(f"def item_{i}(): pass\n" for i in range(300)))
        self.put("![x](demo).py", "def hello(): pass\n")
        saved = self.read("--save-reports")["data"]
        md = next(self.output.rglob("INDEX.md")).read_bytes()
        self.assertLessEqual(len(md), 8192)
        self.assertNotIn(b"![x](demo)", md)
        report = self.query()
        self.assertIn(report["summary_key"].encode(), md)
        self.assertIn(b"index --at S001", md)
        self.assertTrue(report["summary"]["truncated"])
        self.assertLessEqual(len(json.dumps(report["summary"], ensure_ascii=False,
                                            separators=(",", ":")).encode()), 6144)
        proofs = {p["id"]: p for p in saved["graph"]["evidence"]}
        for row in report["summary"]["declarations"]:
            self.assertEqual(proofs[row["site"]["id"]], row["site"])
        self.assertEqual(len(saved["graph"]["nodes"]), 303)

    @unittest.skipUnless(TS, "needs TS parser")
    def test_ticket_handoff_and_unverified_claims(self):
        for path, source in ticket_sources("C").items():
            self.put(path, source)
        self.invoke("--request", "/read-codebase deep", "--save-reports")
        md = next(self.output.rglob("INDEX.md")).read_text(encoding="utf8")
        self.assertIn("Static flows", md)
        self.assertIn("5 alternatives", md)
        self.assertIn("flow", md)
        self.new_agent()
        d = self.query()
        self.assertEqual(d["summary"]["routes"][0]["path"], "/tickets")
        cited = self.query('ask "Siapa boleh melihat tiket?" --at S001')
        self.assertIn("owner", str(cited["context"]["facts"]))
        self.assertIn("unresolved_dependency", cited["gaps"])
        self.assertEqual(self.query('ask "Did delivery succeed?" --at S001')["status"], "UNKNOWN")
        self.assertIsNone(self.query('flow "GET /tickets" --at S001')["flows"][0]["execution"])

    def test_dynamic_endpoint_and_conflicting_document(self):
        self.put("a.py", "from fastapi import FastAPI\napp = FastAPI()\n"
                 "@app.get(PATH)\ndef unknown(): pass\n@app.get('/orders')\ndef orders(): pass\n")
        self.put("README.md", "POST /orders\n")
        self.read()
        self.new_agent()
        self.assertIsNone(self.query(status=2, code="CONFLICTS_FOUND")["summary"])
        self.put("README.md", "GET /orders\n")
        self.invoke("--request", "/update")
        self.assertIn("unknown_path", self.query()["summary"]["backend_gaps"])
        self.assertEqual(self.query('ask "GET /invented"')["status"], "UNKNOWN")

    @unittest.skipUnless(TS, "needs TS parser")
    def test_failure_is_a_branch_not_an_observation(self):
        for path, source in application().items():
            self.put(path, source)
        self.invoke("--request", "/read-codebase deep")
        self.new_agent()
        version = self.query()["snapshot"]
        route, = self.query(f'flow "POST /tickets" --at {version}')["flows"]
        self.assertIn("403", str(route["alternatives"]))
        self.assertIn("rollback", str(route["alternatives"]))
        self.assertIsNone(route["execution"])

    def test_lane_isolation_and_unresolved_git(self):
        self.put(".git/HEAD", "ref: refs/heads/main\n")
        self.seed()
        self.put(".git/HEAD", "ref: refs/heads/other\n")
        result = self.query("index --at S001", 2, "DIFFERENT_ACTIVE_INPUTS")
        self.assertEqual(result["freshness"], "current")
        self.assertIsNone(result["summary"])
        self.assertIsNone(result["active"])
        self.put(".git/HEAD", "unrecognized\n")
        self.read()
        self.assertIsNone(self.query(status=2, code="UNKNOWN_LANE")["summary"])

    def test_update_no_export_large_utf8_and_preflight(self):
        self.put("main.py", "".join("def " + "É" * 400 + str(i) + "(): pass\n" for i in range(25)))
        self.read()
        self.invoke("--request", "/update")
        result = self.query()
        self.assertEqual(result["snapshot"], "S002")
        self.assertTrue(result["summary"]["truncated"])
        self.assertLessEqual(len(json.dumps(result["summary"], ensure_ascii=False,
                                            separators=(",", ":")).encode()), 6144)
        md = subprocess.run(self.cmd + ["--request", "/read-codebase index", "--format", "markdown"],
                            check=True, capture_output=True, timeout=25).stdout
        self.assertLessEqual(len(md), 8192)
        self.assertIn("É", md.decode())
        check = self.invoke("--request", "/read-codebase index --at S001", "--check")
        self.assertFalse(check["data"]["executed"])
        self.assertFalse(list(self.output.rglob("INDEX.md")))
