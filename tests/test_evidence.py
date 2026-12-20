"""Black-box checks on disposable fixtures. Neither queries nor verification may write."""
from contextlib import closing
import json
import sqlite3
import unittest

from test_operations import state
from test_structural import StructuralFixture, TS
from ticket_fixture import ticket_sources


class EvidenceTests(StructuralFixture):
    def query(self, expr, expected=0, code=None):
        before = state(self.target), state(self.output)
        response = self.invoke("--request", "/read-codebase " + expr, expected=expected, no_site=True)
        self.assertEqual(before, (state(self.target), state(self.output)))
        if code:
            self.assertIn(code, [d["code"] for d in response["diagnostics"]])
        return response["data"]

    def seed(self):
        self.put("store.py", "def load(): return 1\n")
        self.put("api.py", "from store import load\ndef endpoint(): return load()\n")
        self.put("other.py", "def unrelated(): pass\n")
        return self.read()["data"]

    def context(self, report):
        c = report["context"]
        size = len(json.dumps(c, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode())
        self.assertEqual(report["budget"]["used_bytes"], size)
        self.assertLessEqual(size, report["budget"]["max_bytes"])
        nodes = {n["id"] for n in c["nodes"]}
        proofs = {p["id"] for p in c["evidence"]}
        for row in c["nodes"] + c["edges"] + c["facts"]:
            self.assertTrue(row["evidence"] and set(row["evidence"]) <= proofs)
            for k in ("source", "target"):
                if k in row:
                    self.assertIn(row[k], nodes)
        return c

    def test_callers_budget_and_history(self):
        saved = self.seed()
        old = self.query('ask "Who calls load?"')
        c = self.context(old)
        self.assertIn("endpoint", str(c))
        self.assertNotIn("unrelated", str(c))
        self.assertIn("calls", {e["kind"] for e in c["edges"]})
        self.assertTrue(all(p in saved["graph"]["evidence"] for p in c["evidence"]))
        self.put("api.py", "def endpoint(): pass\n")
        self.invoke("--request", "/update")
        self.assertEqual(self.query('ask "Who calls load?" --at S001')["context"], c)
        self.assertFalse(self.query('ask "Who calls load?"')["context"]["edges"])
        tiny = self.query('ask "load" --budget 512 --at S001')
        self.assertTrue(tiny["truncated"])
        self.context(tiny)

    def test_ambiguous_absent_private_and_invalid(self):
        self.put("a.py", "def find(): pass\n")
        self.put("b.py", "def find(): pass\n")
        self.read()
        self.assertEqual(self.query('ask "find"')["reason"], "ambiguous")
        self.assertEqual(self.query('ask "Who calls find?"')["reason"], "ambiguous")
        self.assertEqual(self.query('ask "a.py::find"')["focus_kind"], "symbol")
        self.assertEqual(self.query('ask "PRIVATE_SENTINEL"')["reason"], "no_match")
        for v in ("0", "511", "01", "65537", "-1", "x"):
            self.query('ask "find" --budget ' + v, 1, "INVALID_ARGUMENT")
        self.query('ask "find" --at S999', 1, "SNAPSHOT_NOT_FOUND")
        self.query('verify --at S999', 1, "SNAPSHOT_NOT_FOUND")

    @unittest.skipUnless(TS, "needs TS parser")
    def test_policy_and_static_limits(self):
        for path, content in ticket_sources("C").items():
            self.put(path, content)
        self.invoke("--request", "/read-codebase deep")
        report = self.query('ask "Siapa boleh melihat tiket?"')
        c = self.context(report)
        labels = " ".join(f["label"] for f in c["facts"])
        for value in ("admin", "member", "owner", "empty list", "GET /tickets"):
            self.assertIn(value, labels)
        self.assertIn("unresolved_dependency", report["gaps"])
        self.assertIn("calls", {edge["kind"] for edge in c["edges"]})
        self.assertNotIn("emit_audit", str(c))
        self.assertFalse(report["truncated"])
        self.assertNotIn("HTTP 401 raised", labels)
        self.assertEqual(self.query('ask "Who can view tickets?"')["context"], c)
        self.assertEqual(self.query("verify")["freshness"], "current")

    def test_endpoint_ambiguity_and_conflict(self):
        self.put("api.py", "from fastapi import FastAPI\napp = FastAPI()\n"
                 "@app.get('/tickets')\ndef one(): pass\n@app.get('/tickets')\ndef two(): pass\n")
        self.read()
        self.assertEqual(self.query('ask "GET /tickets"')["reason"], "ambiguous")
        d = self.query("verify", 2, "CONFLICTS_FOUND")
        self.assertEqual(d["freshness"], "current")
        self.assertEqual(d["conflicts"][0]["kind"], "duplicate_registration")

    def test_docs_conflict_only_on_matched_hash(self):
        self.put("api.py", "from fastapi import FastAPI\napp = FastAPI()\n"
                 "@app.get('/tickets')\ndef one(): pass\n")
        self.put("README.md", "# API\nPOST /tickets\nPRIVATE_SENTINEL\n")
        self.read()
        d = self.query("verify", 2, "CONFLICTS_FOUND")
        self.assertEqual(d["conflicts"][0]["kind"], "documented_method")
        self.put("README.md", "DELETE /tickets\n")
        self.assertFalse(self.query("verify", 2, "STALE_EVIDENCE")["conflicts"])

    def test_verify_deleted_changed_added_and_previous(self):
        self.seed()
        self.assertEqual(self.query("verify")["integrity"], "ok")
        self.put("store.py", "def load(): return 2\n")
        (self.target / "api.py").unlink()
        self.put("extra.py", "pass\n")
        self.put(".env", "PRIVATE_SENTINEL")
        d = self.query("verify", 2, "STALE_EVIDENCE")
        self.assertEqual(d["changes"], {"changed": 1, "added": 1, "unavailable": 1})
        self.assertEqual({p["path"] for p in d["unavailable_sources"]}, {"api.py", "store.py"})
        self.assertGreater(d["stale_evidence"], 0)
        self.invoke("--request", "/update")
        self.assertEqual(self.query("verify")["freshness"], "current")
        self.assertEqual(self.query("verify --at S001", 2)["active"], "S002")

    def test_inventory_scope_and_no_baseline(self):
        self.query("verify", 1, "NO_BASELINE")
        self.assertFalse(self.output.exists())
        self.put("a.py", "pass")
        self.invoke("--request", "/read")
        self.query('ask "a"', 1, "GRAPH_UNAVAILABLE")
        self.assertEqual(self.query("verify")["evidence_count"], 0)
        self.put(".gitignore", "never.py\n")
        self.assertTrue(self.query("verify", 2)["scope_changed"])

    def test_corrupt_graph_object(self):
        self.seed()
        with closing(sqlite3.connect(next(self.output.glob("*/index.sqlite")))) as db, db:
            db.execute("UPDATE objects SET body=?", (b"PRIVATE_SENTINEL",))
        self.assertIsNone(self.query("verify", 1, "INDEX_CORRUPT"))

    def test_dangling_reference_even_with_new_checksum(self):
        from test_graph import GraphTests
        self.seed()
        GraphTests.replace_object(self, "graph_hash", lambda g: g["edges"][0].update(target="missing"))
        self.assertIsNone(self.query("verify", 1, "BROKEN_REFERENCE"))
        self.assertIsNone(self.query('ask "load"', 1, "INDEX_CORRUPT"))

    def test_forged_proof_line(self):
        from test_graph import GraphTests
        self.seed()
        GraphTests.replace_object(self, "graph_hash", lambda g: g["evidence"][0].update(lines=[999, 999]))
        self.query("verify", 1, "BROKEN_REFERENCE")

    def test_verify_partial_inputs_do_not_imply_deletion(self):
        self.seed()
        self.put("package.json", "{")
        report = self.query("verify", 2, "INCOMPLETE_INVENTORY")
        self.assertIsNone(report["changes"])
        self.assertEqual(report["freshness"], "unknown")
        self.assertIsNone(report["stale_evidence"])

    def test_qualified_callers_have_no_fallback(self):
        self.seed()
        c = self.context(self.query('ask "Siapa yang memanggil store.py::load?"'))
        self.assertEqual([e["kind"] for e in c["edges"]], ["calls"])
        self.assertEqual(self.query('ask "Who calls missing.py::load?"')["reason"], "no_match")

    def test_empty_catalog_and_unknown_policy(self):
        self.put("api.py", "from fastapi import FastAPI\napp = FastAPI()\n"
                 "@app.get('/tickets')\ndef listing(): pass\n")
        self.read()
        self.assertEqual(self.query('ask "Who can view tickets?"')["reason"], "authorization_unknown")
        self.assertEqual(self.query('ask "POST /tickets"')["reason"], "no_match")
        self.assertEqual(self.query('ask "GET /tickets" --budget 512')["status"], "UNKNOWN")
