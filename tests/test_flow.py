"""Saved static traces and deep snapshots. Never import fixture application code."""
import json
import unittest

from layers_fixture import application
from test_operations import state
from test_structural import StructuralFixture, TS
from ticket_fixture import ticket_sources


class FlowTests(StructuralFixture):
    def seed(self, files):
        for name, content in files.items():
            self.put(name, content)

    def deep(self, *flags):
        before = state(self.target)
        data = self.invoke("--request", "/read-codebase deep", *flags)["data"]
        self.assertEqual(before, state(self.target))
        self.assertEqual(data["manifest"]["profile"]["depth"], "deep")
        self.assertEqual((data["run"]["requested"], data["run"]["actual"]), ("deep", "full"))
        return data

    def query(self, term, suffix="", code=0):
        before = state(self.target), state(self.output)
        request = "/read-codebase flow " + json.dumps(term) + suffix
        reply = self.invoke("--request", request, expected=code, no_site=True)
        self.assertEqual(before, (state(self.target), state(self.output)))
        return reply["diagnostics"][0]["code"] if code else reply["data"]

    @unittest.skipUnless(TS, "needs TS parser")
    def test_ticket_policy_and_consumer_boundary(self):
        self.seed(ticket_sources("C"))
        saved = self.deep()
        report = self.query("Daftar tiket")
        flow, = report["flows"]
        self.assertEqual(saved["flows"], [flow])
        self.assertEqual(self.query("list_tickets")["flows"], [flow])
        self.assertEqual(self.query("Board")["flows"], [flow])
        self.assertEqual(self.query("GET /tickets")["flows"], [flow])
        labels = " ".join(s["label"] for s in flow["steps"])
        ordered = ["require_user", "fetch_rows", "visible_rows", "emit_audit", "tickets.listed", "items"]
        self.assertEqual([labels.index(k) for k in ordered], sorted(labels.index(k) for k in ordered))
        self.assertNotIn("record_audit", labels)
        self.assertIn("response.items", labels)
        self.assertIn("record_audit", str(flow["async_candidates"]))
        self.assertIsNone(flow["consumption"])
        self.assertIn("unresolved_dependency", flow["gaps"])
        cases = str(flow["alternatives"])
        for token in ("admin", "member", "owner", "empty list", "401"):
            self.assertIn(token, cases)
        self.assertNotIn("HTTP 401 raised", cases)
        self.assertIn("not (role == admin) and not (role == member)", cases)
        self.assertTrue(all(s["evidence"] for k in ("steps", "alternatives", "async_candidates") for s in flow[k]))
        proofs = {p["id"]: p for p in report["evidence"]}
        for group in ("steps", "alternatives", "async_candidates"):
            for step in flow[group]:
                for key in step["evidence"]:
                    self.assertIn(proofs[key], saved["graph"]["evidence"])

    @unittest.skipUnless(TS, "needs TS parser")
    def test_ui_permissions_and_failure_paths(self):
        self.seed(application())
        self.deep()
        data = self.query("Create a ticket")
        flow, = data["flows"]
        self.assertEqual(self.query("onSubmit")["flows"], [flow])
        labels = " ".join(s["label"] for s in flow["steps"])
        for value in ("onSubmit", "POST /tickets", "change", "tickets", "commit", "tickets.audit"):
            self.assertIn(value, labels)
        self.assertNotIn("rollback", labels)
        alternatives = str(flow["alternatives"])
        for token in ("403", "member", "rollback", "Exception"):
            self.assertIn(token, alternatives)
        self.assertIn("http_routing_unverified", flow["gaps"])
        self.assertIn("no_consumer", flow["gaps"])
        self.assertNotIn("hidden.invalid", json.dumps(data))

    def test_history_update_reuse_and_depth_change(self):
        files = {n: s for n, s in ticket_sources("A").items() if n.endswith(".py")}
        self.seed(files)
        self.read()
        self.assertIn("structural_only", self.query("GET /tickets")["flows"][0]["gaps"])
        saved = self.deep("--save-reports")
        self.assertEqual(saved["summary"], "profile_changed")
        self.assertEqual(len(list(self.output.rglob("INDEX.md"))), 1)
        old = self.query("/tickets")
        reuse = self.invoke("--request", "/update")["data"]
        self.assertEqual(reuse["run"]["actual"], "reuse")
        self.assertEqual(reuse["manifest"]["profile"]["depth"], "deep")
        self.assertEqual(reuse["flows"], saved["flows"])
        self.put("service/routes.py", files["service/routes.py"].replace('"items"', '"results"'))
        update = self.invoke("--request", "/update")["data"]
        self.assertEqual(update["run"]["metrics"]["parsed"], 1)
        self.assertIn("results", str(update["flows"]))
        self.assertEqual(update["graph"], self.deep()["graph"])
        (self.target / "service/routes.py").unlink()
        self.assertEqual(self.query("/tickets", " --at S002")["flows"], old["flows"])
        for action in ("layers", "architecture", "graph", "show S002", "diff S002 S004"):
            self.invoke("--request", "/read-codebase " + action)
        diff = self.invoke("--request", "/read-codebase diff S001 S002", expected=2)
        self.assertIn("DEPTH_CHANGED", diff["data"]["reasons"])

    def test_ambiguity_empty_and_private_operand(self):
        for name in ("desk", "other"):
            self.put(name + ".py", "from fastapi import FastAPI\napp=FastAPI()\n@app.get('/x')\ndef get_x(): pass\n")
        self.deep()
        ambiguous = self.query("GET /x")
        self.assertFalse(ambiguous["flows"])
        self.assertEqual(ambiguous["reason"], "ambiguous_flow")
        self.assertEqual(len(ambiguous["candidates"]), 2)
        scoped = self.query("desk.py::app GET /x")
        self.assertEqual(scoped["flows"][0]["service"], "desk.py::app")
        self.assertEqual(self.query("PRIVATE_SENTINEL")["reason"], "no_match")

    def test_errors_and_atomic_failure(self):
        self.assertEqual(self.query("x", code=1), "NO_BASELINE")
        self.invoke("--request", "/read")
        self.assertEqual(self.query("x", code=1), "GRAPH_UNAVAILABLE")
        self.assertEqual(self.query("x", " --at S999", 1), "SNAPSHOT_NOT_FOUND")
        self.assertFalse(self.deep()["flows"])
        self.put("broken.py", "def bad(\n")
        self.invoke("--request", "/read-codebase deep", expected=2)
        self.assertEqual(self.query("x")["snapshot"], "S002")
        for invalid in (("--profile", "inventory"), ("--save-graph",), ("--save-viewer",)):
            self.invoke("--request", "/read-codebase deep", *invalid, expected=1)

    def test_deep_bounds_and_selection_outside_preview(self):
        self.put("app.py", "from fastapi import FastAPI\napp=FastAPI()\n" + "".join(
            f"@app.get('/v{i:02}')\ndef endpoint{i}(): return {i}\n" for i in range(23)))
        data = self.deep()
        self.assertTrue(data["truncated"])
        self.assertEqual((len(data["flows"]), data["matches"]), (20, 23))
        flow, = self.query("GET /v22")["flows"]
        self.assertEqual(flow["handler"], "endpoint22")

    def test_corrupted_control_proof(self):
        from test_graph import GraphTests
        self.put("app.py", "def read(): return 1\n")
        self.deep()
        GraphTests.replace_object(self, "graph_hash", lambda g: g["control"][0].update(site="bad"))
        self.assertEqual(self.query("read", code=1), "INDEX_CORRUPT")

    def test_compound_permission_is_not_a_single_role_rule(self):
        self.put("app.py", """from fastapi import FastAPI
app = FastAPI()
@app.get("/items")
def items(user, rows):
    if user.role == "admin" and user.active:
        visible = rows
    else:
        visible = []
    return visible
""")
        self.deep()
        flow, = self.query("GET /items")["flows"]
        self.assertFalse(any(s["kind"] == "decision" for s in flow["alternatives"]))
        self.assertIn("outcome unknown", str(flow["alternatives"]))

    def test_cycle_and_no_raw_payload(self):
        self.put("a.py", """from fastapi import FastAPI
app=FastAPI()
@app.get("/cycle")
def first():
    second()
    return {"ok": "PRIVATE_SENTINEL"}
def second(): first()
""")
        self.deep()
        flow, = self.query("GET /cycle")["flows"]
        self.assertIn("cycle", flow["gaps"])
        self.assertLess(len(flow["steps"]), 10)
        self.assertFalse(any(b"PRIVATE_SENTINEL" in p.read_bytes() for p in self.output.rglob("*") if p.is_file()))
