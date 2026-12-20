"""Impact is a query against verified snapshots. Never run target programs or tests."""
import json
import unittest

from layers_fixture import application
from test_operations import state
from test_structural import StructuralFixture, TS
from ticket_fixture import ticket_sources


class ImpactTests(StructuralFixture):
    def seed(self, files):
        for name, content in files.items():
            self.put(name, content)
        return self.read()["data"]

    def query(self, target, version="", error=None, *flags):
        request = "/read-codebase impact " + json.dumps(target) + (" --at " + version if version else "")
        before = state(self.target), state(self.output)
        response = self.invoke("--request", request, *flags, expected=int(bool(error)), no_site=True)
        self.assertEqual(before, (state(self.target), state(self.output)))
        if error:
            self.assertEqual(response["diagnostics"][0]["code"], error)
            self.assertIsNone(response["data"])
            return
        self.assertEqual(response["operation"], "impact")
        return response["data"]

    @staticmethod
    def names(report, group):
        names = {n["id"]: n["name"] for n in report["nodes"]}
        return {names[item["source"]] for item in report[group]}

    def test_reverse_paths_test_candidates_and_imports(self):
        saved = self.seed({
            "store.py": "def load(): return 1\n",
            "routes.py": "from store import load as get\ndef route():\n    get()\n    return get()\n",
            "tests/test_routes.py": "from routes import route\ndef test_board(): return route()\n",
            "unused.py": "from store import load\n",
            "tests/test_unused.py": "from store import load\n",
            "tests/test_name_only.py": "def test_load(): pass\n",
        })
        data = self.query("load")
        self.assertEqual(data, self.query(data["focus"]))
        self.assertEqual(data, self.query("store.py::load"))
        self.assertEqual(self.names(data, "direct_callers"), {"route"})
        self.assertEqual(self.names(data, "transitive"), {"test_board"})
        self.assertEqual({r["module"] for r in data["test_candidates"]}, {"tests/test_routes.py", "tests/test_unused.py"})
        self.assertEqual({r["basis"] for r in data["test_candidates"]}, {"calls", "import_only"})
        self.assertTrue(all(r["executed"] is None for r in data["test_candidates"]))
        self.assertEqual(data["plan"]["status"], "PLANNED")
        self.assertFalse(data["plan"]["applied"])
        self.assertTrue(data["assumptions"])
        proofs = {p["id"]: p for p in data["evidence"]}
        self.assertTrue(all(p in saved["graph"]["evidence"] for p in proofs.values()))
        direct, = data["direct_callers"]
        self.assertEqual(sorted(proofs[i]["lines"] for i in direct["evidence"] if proofs[i].get("role") == "call"),
                         [[3, 3], [4, 4]])
        via, = data["transitive"]
        self.assertEqual(via["path"], [via["source"], direct["source"], data["focus"]])
        self.assertEqual(via["distance"], 2)
        self.assertLessEqual(set(direct["evidence"]), set(via["evidence"]))

    def test_diamond_cycle_and_depth_limit(self):
        self.seed({"lib.py": "def root(): return merge()\ndef a(): return root()\ndef b(): return root()\n"
                   "def merge(): return a() + b()\n" +
                   "".join(f"def step{i}(): return " + (f"step{i-1}" if i else "merge") + "()\n" for i in range(14))})
        data = self.query("root")
        self.assertEqual(self.names(data, "direct_callers"), {"a", "b"})
        self.assertNotIn("root", self.names(data, "transitive"))
        self.assertEqual(len(self.names(data, "transitive")), len(data["transitive"]))
        self.assertEqual(data["transitive"][0]["distance"], 2)
        self.assertTrue(data["truncated"])
        self.assertEqual(max(r["distance"] for r in data["transitive"]), 12)

    def test_version_change_delete_restore_and_diff(self):
        original = "from lib import service\ndef route(): return service()\n"
        self.seed({"lib.py": "def service(): pass\n", "app.py": original})
        first = self.query("service")
        self.put("app.py", "def route(): pass\n")
        self.invoke("--request", "/update")
        self.assertFalse(self.query("service")["direct_callers"])
        self.put("app.py", original)
        self.invoke("--request", "/update")
        self.assertEqual(first["direct_callers"], self.query("service")["direct_callers"])
        (self.target / "lib.py").unlink()
        self.invoke("--request", "/update")
        self.query("service", error="SYMBOL_NOT_FOUND")
        historical = self.query("service", "S001")
        self.assertEqual(historical["active"], "S004")
        self.assertEqual(historical["evidence"], first["evidence"])
        for a, b in (("S003", "S004"), ("S004", "S003")):
            diff = self.invoke("--request", f"/read-codebase diff {a} {b}")["data"]
            self.assertTrue(any(r["module"] == "app.py" and r["snapshot"] == "S003" for r in diff["impact"]))

    def test_ambiguous_private_and_invalid_requests(self):
        self.query("x", error="NO_BASELINE")
        self.invoke("--request", "/read")
        self.query("x", error="GRAPH_UNAVAILABLE")
        self.seed({"one.py": "def find(): pass\n", "two.py": "def find(): pass\n"})
        self.query("find", error="AMBIGUOUS_SYMBOL")
        self.query("PRIVATE_SENTINEL", error="SYMBOL_NOT_FOUND")
        self.query("find", "S999", "SNAPSHOT_NOT_FOUND")
        self.query("find", "", "INVALID_ARGUMENT", "--save-reports")
        self.query("find", "", "INVALID_ARGUMENT", "--profile", "inventory")
        self.assertFalse(self.query("one.py::find")["direct_callers"])

    @unittest.skipUnless(TS, "needs TS grammar")
    def test_http_and_queue_are_not_callers(self):
        self.seed(ticket_sources("C"))
        data = self.query("emit_audit")
        self.assertEqual(self.names(data, "direct_callers"), {"list_tickets"})
        self.assertFalse(data["transitive"])
        contract, = data["contracts"]
        self.assertEqual((contract["method"], contract["path"]), ("GET", "/tickets"))
        http, = data["http_candidates"]
        names = {n["id"]: n["name"] for n in data["nodes"]}
        self.assertIn("Board", [names[key] for key in http["ui"]])
        self.assertIsNone(http["routing_verified"])
        link, = data["async_candidates"]
        self.assertEqual(names[link["consumer"]], "record_audit")
        self.assertIsNone(link["consumption"])
        worker = self.query("record_audit")
        self.assertFalse(worker["direct_callers"])
        self.assertEqual(worker["async_candidates"][0]["topic"], "tickets.listed")
        self.assertTrue(data["plan"]["checks"])

    @unittest.skipUnless(TS, "needs TS grammar")
    def test_orm_dependency_and_ambiguous_origin(self):
        self.seed(application())
        data = self.query("desk/models.py::Ticket")
        self.assertFalse(data["direct_callers"])
        self.assertIn("create", self.names(data, "related"))
        self.assertEqual(data["contracts"][0]["path"], "/tickets")
        auth = self.query("member")
        self.assertTrue(auth["contracts"])
        self.assertFalse(auth["direct_callers"])
        self.assertTrue(self.query("change")["http_candidates"])
        self.put("public.py", "from fastapi import FastAPI\napp=FastAPI()\n@app.post('/tickets')\ndef other(): pass\n")
        self.invoke("--request", "/update")
        report = self.query("change")
        self.assertFalse(report["http_candidates"])
        self.assertIn("ambiguous_endpoint", report["gaps"])

    @unittest.skipUnless(TS, "needs TS grammar")
    def test_frontend_client_does_not_make_backend_a_local_caller(self):
        self.seed(application())
        report = self.query("saveTicket")
        self.assertIn("TicketForm.submit", self.names(report, "direct_callers"))
        self.assertIn("TicketForm", self.names(report, "related"))
        self.assertEqual(report["contracts"][0]["basis"], "client_binding")
        self.assertEqual(len(report["http_candidates"]), 1)
        self.assertNotIn("create", self.names(report, "transitive") | self.names(report, "related"))
        self.assertFalse(report["async_candidates"])

    def test_fanout_is_bounded_and_reproducible(self):
        self.seed({"big.py": "def leaf(): pass\n" + "".join(f"def caller{i}(): leaf()\n" for i in range(105))})
        report = self.query("leaf")
        self.assertTrue(report["truncated"])
        self.assertIn("callers", report["limits"]["reached"])
        self.assertEqual(len(report["direct_callers"]), 100)
        self.assertEqual(report, self.query("leaf"))

    def test_legacy_partial_layers_do_not_suppress_calls(self):
        from test_graph import GraphTests
        self.seed({"lib.py": "def load(): pass\ndef board(): load()\n"})
        GraphTests.replace_object(self, "config_hash", lambda p: p["parser"].pop("events"))
        result = self.query("load")
        self.assertEqual(self.names(result, "direct_callers"), {"board"})
        self.assertIn("EVENTS_UNAVAILABLE", result["gaps"])

    def test_file_target_and_class_scope(self):
        self.seed({"service.py": "class TicketService:\n    def run(self): pass\ndef helper(): pass\n",
                   "api.py": "from service import helper, TicketService\ndef endpoint(): helper()\n"})
        self.assertEqual(self.names(self.query("service.py"), "direct_callers"), {"endpoint"})
        self.assertFalse(self.query("TicketService")["direct_callers"])
        self.assertTrue(self.query("TicketService")["references"])

    def test_legacy_no_call_capability(self):
        from test_graph import GraphTests
        self.seed({"example.py": "def api(): pass\n"})
        GraphTests.replace_object(self, "config_hash", lambda p: p["parser"].pop("calls"))
        self.query("api", error="CALLS_UNAVAILABLE")
