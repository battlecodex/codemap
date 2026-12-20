"""P3.3. Exercise the installed CLI against temporary projects only."""
from contextlib import closing
import json
import sqlite3
import unittest

import test_operations as fixture


class HistoryTests(unittest.TestCase):
    setUp = fixture.OperationTests.setUp
    call = fixture.OperationTests.call

    def read(self):
        return self.call("read", "--profile", "structural")["data"]

    def put(self, name, source):
        path = self.target / name
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_bytes(source.encode())
        return path

    def test_empty_and_invalid_queries(self):
        self.assertEqual(self.call("history")["data"]["versions"], [])
        for req in ("show S001", "diff S001 S002"):
            self.assertEqual(self.call(req, code=1)["diagnostics"][0]["code"], "SNAPSHOT_NOT_FOUND")
        for req in ("history", "show S001", "diff S002 S001"):
            for args in (["--save-reports"], ["--profile", "structural"]):
                self.assertEqual(self.call(req, *args, code=1)["diagnostics"][0]["code"], "INVALID_ARGUMENT")
        self.assertFalse(self.output.exists())

    def test_first_update_alias_noop_and_forced_reread(self):
        a = self.call("/update")["data"]
        self.assertEqual((a["run"]["reason"], a["run"]["actual"]), ("NO_BASELINE", "full"))
        self.assertEqual(a["manifest"]["profile"]["depth"], "inventory")
        self.assertIsNone(a["architecture"])
        self.assertEqual(self.call("update")["data"]["run"]["actual"], "reuse")
        b = self.call("$read-codebase update", "--profile", "structural")["data"]
        self.assertEqual(b["run"]["reason"], "PROFILE_CHANGED")
        self.assertIsNone(b["architecture"])
        c = self.call("/update", "--save-reports")["data"]
        self.assertEqual(c["run"]["actual"], "reuse")
        self.assertEqual(c["run"]["metrics"]["parsed"], 0)
        self.assertEqual(c["graph"], b["graph"])
        self.assertEqual(c["manifest"]["parent"], "S003")
        self.assertIn("reports", c)
        self.assertEqual(c["architecture"]["nodes"]["added"], 0)
        with closing(sqlite3.connect(next(self.output.glob("*/index.sqlite")))) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM objects WHERE digest=?",
                                        (c["manifest"]["graph_hash"],)).fetchone()[0], 1)
        d = self.read()
        self.assertEqual((d["run"]["actual"], d["run"]["metrics"]["parsed"]), ("full", 1))
        self.assertEqual(d["manifest"]["parent"], "S004")
        self.assertEqual(d["graph"], c["graph"])

    def test_historical_views_after_deletion_and_failed_attempt(self):
        old = self.put("old.py", "def gone(): pass\n")
        a = self.call("update", "--profile", "structural")["data"]
        self.assertEqual(a["run"]["reason"], "NO_BASELINE")
        old.unlink()
        self.call("update")
        self.put("main.py", "def bad(")
        self.call("update", code=2)
        state = fixture.state(self.output)
        history = self.call("history")["data"]
        self.assertEqual([r["snapshot"] for r in history["versions"]], ["S001", "S002"])
        row = history["versions"][1]
        self.assertEqual((row["parent"], row["actual"], row["summary"]), ("S001", "incremental", "changed"))
        self.assertEqual(row["architecture"]["nodes"]["removed"], 2)
        show = self.call("show S001")["data"]
        self.assertEqual(show["active"], "S002")
        self.assertEqual(show["manifest"], a["manifest"])
        self.assertEqual(show["graph"], a["graph"])
        self.assertEqual(self.call("show S099", code=1)["diagnostics"][0]["code"], "SNAPSHOT_NOT_FOUND")
        for req in ("history", "show S001", "diff S002 S001"):
            md = self.call(req, "--format", "markdown")
            self.assertIn("S001", md)
            self.assertIn("S002", md)
        self.assertEqual(fixture.state(self.output), state)

    def test_endpoint_diff_reverse_and_reverting(self):
        first = self.read()
        path = self.put("added.py", "def new(): pass\n")
        second = self.call("update")["data"]
        path.unlink()
        self.call("update")
        before = fixture.state(self.output)
        forward = self.call("diff S001 S002")["data"]
        reverse = self.call("diff S002 S001")["data"]
        self.assertEqual((forward["files"][0]["kind"], reverse["files"][0]["kind"]), ("added", "removed"))
        self.assertEqual(forward["files"][0]["after"], reverse["files"][0]["before"])
        self.assertTrue(forward["structure"])
        proofs = {e["id"] for e in second["graph"]["evidence"]}
        for item in forward["structure"]:
            self.assertIsNone(item["before"])
            self.assertTrue(set(item["after"]["evidence"]) <= proofs)
        for expr in ("diff S001 S003", "diff S001 S001"):
            result = self.call(expr)["data"]
            for key in ("files", "structure", "evidence_changes", "impact"):
                self.assertEqual(result[key], [])
            self.assertEqual(result["compatibility"], "full")
            self.assertIsNone(result["flows"])
            self.assertIsNone(result["contracts"])
        self.assertEqual(self.call("show S003")["data"]["graph"], first["graph"])
        self.assertEqual(fixture.state(self.output), before)

    def test_evidence_only_and_transitive_impact(self):
        self.put("api.py", "from logic import run\nrun()")
        self.put("logic.py", "from rules import check\ndef run(): check()")
        self.put("rules.py", "def check(): pass")
        a = self.read()
        self.put("rules.py", "\n\ndef check(): pass")
        b = self.call("update")["data"]
        diff = self.call("diff S001 S002")["data"]
        self.assertEqual(diff["structure"], [])
        self.assertTrue(diff["evidence_changes"])
        self.assertEqual(b["architecture"]["evidence_changes"], len(diff["evidence_changes"]))
        impact = {item["module"]: item for item in diff["impact"]}
        self.assertEqual(impact["api.py"]["path"], ["api.py", "logic.py", "rules.py"])
        self.assertEqual(impact["api.py"]["distance"], 2)
        for item in impact.values():
            self.assertEqual(item["status"], "INFERRED")
            version = {"S001": a, "S002": b}[item["snapshot"]]
            self.assertTrue(set(item["evidence"]) <= {e["id"] for e in version["graph"]["evidence"]})
        self.assertIn("Architecture", self.call("diff S001 S002", "--format", "markdown"))

    def test_scope_change_limited_no_false_deletion(self):
        self.put("skip.py", "pass")
        self.read()
        self.put(".read-codebaseignore", "skip.py\n")
        self.put("main.py", "pass")
        self.call("update")
        partial = self.call("diff S001 S002", code=2)
        diff = partial["data"]
        self.assertEqual(diff["compatibility"], "limited")
        self.assertIn("SCOPE_CHANGED", diff["reasons"])
        self.assertEqual([f["key"] for f in diff["files"]], ["main.py"])
        self.assertIsNone(diff["structure"])
        self.assertIsNone(diff["impact"])
        self.assertTrue(partial["diagnostics"])
        self.put(".read-codebaseignore", "*.py\npackage.json\n")
        self.call("update")
        self.assertEqual(self.call("diff S001 S003", code=1)["diagnostics"][0]["code"], "INCOMPATIBLE_SNAPSHOT")

    def test_inventory_rename_and_profile_switch(self):
        self.call("read")
        (self.target / "main.py").rename(self.target / "renamed.py")
        self.call("/update")
        d = self.call("diff S001 S002")["data"]
        self.assertEqual([f["kind"] for f in d["files"]], ["renamed"])
        self.assertIsNone(d["structure"])
        self.assertIsNone(d["architecture"])
        self.read()
        self.assertEqual(self.call("diff S002 S003", code=2)["data"]["compatibility"], "limited")

    def test_cross_lane_history_and_selection(self):
        self.put(".git/HEAD", "ref: refs/heads/main\n")
        self.read()
        self.put(".git/HEAD", "ref: refs/heads/other\n")
        self.put("other.py", "pass")
        self.call("update", "--profile", "structural")
        self.put(".git/HEAD", "ref: refs/heads/main\n")
        self.call("update")
        history = self.call("history")["data"]
        self.assertEqual([v["parent"] for v in history["versions"]], [None, None, "S001"])
        self.assertEqual(history["active"], "S003")
        self.assertEqual(self.call("show S002")["data"]["manifest"]["lane"], "branch/other")
        diff = self.call("diff S001 S002")["data"]
        self.assertEqual(diff["files"][0]["key"], "other.py")
        self.assertEqual(diff["active"], "S003")

    def test_damaged_snapshot_or_run_never_silently_substituted(self):
        a = self.read()
        self.put("extra.py", "pass")
        self.read()
        db_path = next(self.output.glob("*/index.sqlite"))
        with closing(sqlite3.connect(db_path)) as db, db:
            db.execute("UPDATE objects SET body=? WHERE digest=?", (b'{}', a["manifest"]["graph_hash"]))
        for req in ("show S001", "diff S001 S002"):
            self.assertEqual(self.call(req, code=1)["diagnostics"][0]["code"], "INDEX_CORRUPT")
        self.assertEqual(self.call("show S002")["data"]["active"], "S002")
        with closing(sqlite3.connect(db_path)) as db, db:
            db.execute("UPDATE runs SET body=?", (b'{}',))
        self.assertEqual(self.call("history", code=1)["diagnostics"][0]["code"], "INDEX_CORRUPT")


if __name__ == "__main__":
    unittest.main()
