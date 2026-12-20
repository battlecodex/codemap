"""Two explicit endpoints, selected directly from the read-only index."""
import json
import re
import sqlite3
from contextlib import closing
import unittest

from test_operations import state
from test_structural import StructuralFixture


class TimelineTests(StructuralFixture):
    def compare(self, pair="S001 S002", *, error=None, partial=False):
        result = self.invoke("--request", "/read-codebase diff " + pair, "--save-viewer",
                             expected=1 if error else 2 if partial else 0, no_site=True)
        if error:
            self.assertEqual(result["diagnostics"][0]["code"], error)
            self.assertIsNone(result["data"])
            return
        data = result["data"]
        self.assertEqual(data["viewer"], "reports/" + pair.replace(" ", "-") + "/graph.html")
        page = self.output / data["project"] / data["viewer"]
        raw, = re.findall(r'<script type="application/json" id="snapshot">(.*?)</script>',
                          page.read_text(encoding="utf8"), re.S)
        self.assertNotIn("<", raw)
        payload = json.loads(raw)
        self.assertEqual([s["snapshot"] for s in payload["versions"]], pair.split())
        self.assertEqual(payload["delta"]["files"], data["files"])
        self.assertEqual(payload["delta"]["reasons"], data["reasons"])
        return payload

    def test_explicit_pair_only_history_and_reverse(self):
        self.put("start.py", "def run(): pass\n")
        a = self.read()["data"]
        interim = self.put("not_for_export.py", "def private_interim(): pass\n")
        self.invoke("--request", "/update")
        interim.unlink()
        self.put("lib.py", "def load(): pass\n")
        self.put("start.py", "from lib import load\ndef run(): load()\n")
        c = self.invoke("--request", "/update")["data"]
        self.put("start.py", "PRIVATE_SENTINEL(")
        before = state(self.target), state(self.output)
        self.invoke("--request", "/read-codebase diff S001 S003")
        self.assertEqual(state(self.output), before[1])
        for pair, endpoints, kind in [("S001 S003", [a,c], "added"), ("S003 S001", [c,a], "removed")]:
            doc = self.compare(pair)
            self.assertNotIn("private_interim", json.dumps(doc))
            self.assertEqual([v["graph"] for v in doc["versions"]], [v["graph"] for v in endpoints])
            self.assertEqual(doc["delta"]["modules"], {"lib.py":kind, "start.py":"modified"})
            self.assertEqual(doc["delta"]["links"], [["start.py","lib.py",kind]])
            self.compare(pair, error="EXPORT_EXISTS")
        self.assertEqual(state(self.target), before[0])
        after = {k:v for k,v in state(self.output).items() if k.name != "graph.html"}
        self.assertEqual(before[1], after)

    def test_file_only_and_evidence_not_structure(self):
        self.put("lib.py", "def load(): pass\n")
        self.put("use.py", "from lib import load\nload()")
        self.read()
        self.put("lib.py", "\n\ndef load(): pass\n")
        self.read()
        delta = self.compare()["delta"]
        self.assertTrue(delta["evidence_changes"])
        self.assertEqual(delta["modules"], {})
        self.assertFalse(delta["links"])
        self.assertEqual(delta["files"][0]["kind"], "modified")

    def test_limited_scope_no_false_deletion(self):
        self.put("kept.py", "pass")
        self.put("hidden.py", "pass")
        self.read()
        self.put(".read-codebaseignore", "hidden.py\n")
        self.invoke("--request", "/update")
        doc = self.compare(partial=True)
        self.assertEqual(doc["delta"]["compatibility"], "limited")
        self.assertIsNone(doc["delta"]["modules"])
        self.assertIsNone(doc["delta"]["links"])
        self.assertEqual(doc["delta"]["files"], [])

    def test_no_substitution_or_overwrite(self):
        self.compare(error="SNAPSHOT_NOT_FOUND")
        self.invoke("--request", "/read")
        self.read()
        self.compare(error="GRAPH_UNAVAILABLE")
        self.compare("S002 S002", error="INVALID_ARGUMENT")
        self.compare("S002 S999", error="SNAPSHOT_NOT_FOUND")
        self.put("third.py", "pass")
        third = self.read()["data"]
        self.assertFalse(list(self.output.rglob("*.html")))
        with closing(sqlite3.connect(next(self.output.glob("*/index.sqlite")))) as db, db:
            db.execute("UPDATE objects SET body=? WHERE digest=?", (b"{}",third["manifest"]["graph_hash"]))
        self.compare("S002 S003", error="INDEX_CORRUPT")
        self.assertFalse(list(self.output.rglob("*.html")))

    def test_rename_lanes_and_no_op(self):
        head = self.put(".git/HEAD", "ref: refs/heads/main\n")
        src = self.put("one.py", "pass")
        self.read()
        self.invoke("--request", "/update")
        self.assertEqual(self.compare()["delta"]["modules"], {})
        head.write_bytes(b"ref: refs/heads/other\n")
        src.rename(self.target / "two.py")
        self.read()
        doc = self.compare("S002 S003")
        self.assertEqual([v["lane"] for v in doc["versions"]], ["branch/main","branch/other"])
        self.assertEqual(doc["delta"]["files"][0]["kind"], "renamed")
        self.assertEqual(doc["delta"]["modules"], {"one.py":"removed","two.py":"added"})


if __name__ == "__main__":
    unittest.main()
