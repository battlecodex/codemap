"""Cross-layer black-box checks. All programs under analysis are inert fixtures."""
import json
import unittest

from layers_fixture import application
from test_operations import state
from test_structural import StructuralFixture, TS


class LayerTests(StructuralFixture):
    def capture(self, files):
        for path, source in files.items():
            self.put(path, source)
        return self.read()["data"]

    def view(self, suffix="", code=0, *flags):
        before = state(self.target), state(self.output)
        result = self.invoke("--request", "/read-codebase layers" + suffix, *flags, expected=code, no_site=True)
        self.assertEqual(before, (state(self.target), state(self.output)))
        return result["diagnostics"][0]["code"] if code else result["data"]

    @unittest.skipUnless(TS, "requires TS grammar")
    def test_snapshot_join_and_evidence(self):
        saved = self.capture(application())
        data = self.view()
        self.assertEqual(data["graph_hash"], saved["manifest"]["graph_hash"])
        self.assertEqual(self.view(), data)
        layers = data["layers"]
        client, = data["clients"]
        self.assertEqual(client["status"], "INFERRED")
        self.assertIn("env", layers["frontend"]["facts"][client["request"]]["unknown"])
        row = data["contracts"][client["contract"]]
        self.assertEqual((row["method"], row["path"]), ("POST", "/tickets"))
        self.assertTrue(row["permissions"])
        perm, = row["permissions"]
        facts = layers["backend"]["facts"]
        self.assertEqual(facts[perm["role"]]["role"], "member")
        self.assertEqual(facts[perm["error"]]["code"], 403)
        self.assertEqual(perm["branch"], "then")
        self.assertEqual({layers["database"]["facts"][i]["kind"] for i in row["data"]},
                         {"write", "transaction", "cache"})
        self.assertEqual(len(row["events"]), 2)
        self.assertIsNone(layers["events"]["consumption"])
        self.assertIsNone(layers["database"]["live_schema"])
        seq = data["diagrams"]["sequence"]
        self.assertIn("sequenceDiagram", seq["mermaid"])
        self.assertIn("403", seq["mermaid"])
        self.assertIn("tickets", seq["mermaid"])
        self.assertTrue(data["diagrams"]["erd"]["relations"])
        evidence = {p["id"]: p for p in data["evidence"]}
        self.assertTrue(all(p in saved["graph"]["evidence"] for p in evidence.values()))
        self.assertTrue({"web/client.ts", "desk/api.py", "desk/auth.py", "desk/storage.py",
                         "web/TicketForm.tsx"} <= {evidence[k]["path"] for k in seq["evidence"]})

    @unittest.skipUnless(TS, "requires TS grammar")
    def test_ambiguous_wrong_method_and_history(self):
        self.capture(application())
        self.put("second.py", "from fastapi import FastAPI\napp=FastAPI()\n@app.post('/tickets')\ndef other(): pass\n")
        self.invoke("--request", "/update")
        data = self.view()
        self.assertEqual(len(data["contracts"]), 2)
        self.assertEqual(data["clients"][0]["reason"], "ambiguous_endpoint")
        self.assertIsNone(data["diagrams"]["sequence"]["mermaid"])
        self.put("web/client.ts", application()["web/client.ts"].replace("POST", "GET"))
        self.invoke("--request", "/update")
        self.assertEqual(self.view()["clients"][0]["reason"], "no_endpoint")
        (self.target / "desk/api.py").unlink()
        self.assertTrue(self.view(" --at S001")["diagrams"]["sequence"]["mermaid"])

    @unittest.skipUnless(TS, "requires TS grammar")
    def test_detached_client_docs_and_mock(self):
        files = application()
        files["web/TicketForm.tsx"] = "export function TicketForm(){ return <form/> }"
        files["mock/demo.ts"] = 'export function unused(){ return fetch("/tickets",{method:"POST"}) }'
        files["README.md"] = "onSubmit calls POST /tickets"
        self.capture(files)
        data = self.view()
        self.assertTrue(all(c["reason"] == "detached_client" for c in data["clients"]))
        self.assertFalse(data["diagrams"]["sequence"]["mermaid"])

    @unittest.skipUnless(TS, "requires TS grammar")
    def test_dynamic_and_disconnected_storage(self):
        files = application()
        files["desk/api.py"] = files["desk/api.py"].replace("    change(db, cache)", "    pass")
        self.capture(files)
        data = self.view()
        self.assertFalse(data["contracts"][0]["data"])
        self.assertIsNone(data["diagrams"]["sequence"]["mermaid"])
        self.put("web/client.ts", "export function saveTicket(title:string){return fetch(title)}")
        self.invoke("--request", "/update")
        self.assertEqual(self.view()["clients"][0]["reason"], "dynamic_request")

    @unittest.skipUnless(TS, "requires TS grammar")
    def test_mock_origin_and_overlapping_template(self):
        files = application()
        files["mock/api.py"] = files.pop("desk/api.py")
        self.capture(files)
        self.assertEqual(self.view()["clients"][0]["reason"], "possible_mock")
        self.put("other.py", "from fastapi import FastAPI\napp=FastAPI()\n@app.post('/{slug}')\ndef handle(slug): pass\n")
        self.invoke("--request", "/update")
        self.assertEqual(self.view()["clients"][0]["reason"], "ambiguous_endpoint")

    def test_bounded_sites(self):
        self.capture({"api.py": "from fastapi import FastAPI\nimport httpx\napp=FastAPI()\n"
                      "@app.get('/many')\ndef many():\n" + "    httpx.get('https://x.invalid')\n" * 101})
        data = self.view()
        row, = data["contracts"]
        self.assertTrue(row["truncated"] and data["truncated"])
        self.assertEqual(len(row["events"]), 100)
        self.assertEqual(len(data["layers"]["events"]["facts"]), 101)

    def test_unknown_fk_and_empty(self):
        self.capture({})
        self.assertFalse(self.view()["contracts"])
        self.put("desk/models.py", application()["desk/models.py"].replace("users.id", "users.missing"))
        self.invoke("--request", "/update")
        self.assertIsNone(self.view()["diagrams"]["erd"]["mermaid"])

    def test_inventory_and_unsupported(self):
        self.invoke("--request", "/read")
        self.assertEqual(self.view("", 1), "GRAPH_UNAVAILABLE")
        self.assertEqual(self.view(" --at S999", 1), "SNAPSHOT_NOT_FOUND")
        self.assertEqual(self.view("", 1, "--save-viewer"), "INVALID_ARGUMENT")

    def test_legacy(self):
        from test_graph import GraphTests
        self.capture({"a.py": "x=1"})
        GraphTests.replace_object(self, "config_hash", lambda p: p["parser"].pop("events"))
        self.assertEqual(self.view("", 1), "EVENTS_UNAVAILABLE")
