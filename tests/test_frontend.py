"""Frontend projections must be reproducible without access to live files."""
from hashlib import sha256
import json
import sqlite3
import unittest
from contextlib import closing

from frontend_fixture import tickets
from test_operations import state
from test_structural import StructuralFixture, TS


@unittest.skipUnless(TS, "requires structural dependencies")
class FrontendTests(StructuralFixture):
    def view(self, suffix="", code=0, *extra):
        before = state(self.target), state(self.output)
        result = self.invoke("--request", "/read-codebase frontend" + suffix, *extra,
                             expected=code, no_site=True)
        self.assertEqual(before, (state(self.target), state(self.output)))
        return result["diagnostics"][0]["code"] if code else result["data"]

    def capture(self, sources):
        for path, content in sources.items():
            self.put(path, content)
        return self.read()["data"]

    def test_ticket_chain_and_provenance(self):
        self.put(".env", "API=PRIVATE_SENTINEL")
        saved = self.capture(tickets())
        data = self.view()
        self.assertEqual(data["snapshot"], "S001")
        graph, proofs = self.check_graph(saved)
        names = {n["id"]: n["name"] for n in data["nodes"]}
        self.assertTrue(all(n in graph["nodes"] for n in data["nodes"]))
        relations = {(names[f["source"]], f["kind"], names[f["target"]])
                     for f in data["facts"] if "target" in f}
        self.assertIn(("Page", "renders", "TicketForm"), relations)
        self.assertIn(("TicketForm", "event", "TicketForm.submit"), relations)
        self.assertIn(("TicketForm.submit", "calls", "saveTicket"), relations)
        by_kind = {f["kind"]: f for f in data["facts"]}
        self.assertEqual(by_kind["route"]["path"], "/tickets/[id]")
        self.assertEqual(by_kind["state"]["setter"], "setTitle")
        self.assertEqual(by_kind["field"]["state"], "title")
        self.assertEqual(by_kind["validation"]["rule"], "required")
        self.assertIn("guard", by_kind)
        self.assertEqual(by_kind["guard"]["states"], ["title"])
        self.assertEqual(by_kind["event"]["form_at"], by_kind["validation"]["form_at"])
        self.assertIn("form", by_kind)
        self.assertTrue(any(f.get("event") == "onChange" and f.get("setter") == "setTitle"
                            for f in data["facts"]))
        request = by_kind["request"]
        self.assertEqual([data["facts"][i]["kind"] for i in request["via"]],
                         ["route", "renders", "event", "calls"])
        self.assertEqual((names[request["source"]], request["method"], request["path"]),
                         ("saveTicket", "POST", "/tickets"))
        self.assertIn("env", request["unknown"])
        self.assertIn("rewrite", request["unknown"])
        self.assertNotIn("target", request)
        self.assertTrue(all(p == proofs[p["id"]] for p in data["evidence"]))
        for fact in data["facts"]:
            self.assertTrue(fact["evidence"] and set(fact["evidence"]) <= proofs.keys())
        self.assertEqual(proofs[request["evidence"][0]]["lines"], [2, 3])

    def test_snapshot_update_reuse_delete(self):
        original = self.capture(tickets())
        first = self.view()
        self.put("web/client.ts", 'export function saveTicket(t:string){return fetch("/v2")}')
        updated = self.invoke("--request", "/update")["data"]
        self.assertEqual(updated["run"]["metrics"]["reused"], 3)
        self.assertEqual(self.view()["snapshot"], "S002")
        self.assertEqual(updated["graph"], self.read()["data"]["graph"])
        self.assertEqual(self.invoke("--request", "/update")["data"]["run"]["actual"], "reuse")
        (self.target / "web/client.ts").unlink()
        self.invoke("--request", "/update")
        self.assertFalse(any(f["kind"] == "request" for f in self.view()["facts"]))
        self.assertEqual(first["facts"], self.view(" --at S001")["facts"])
        self.assertEqual(original["manifest"]["graph_hash"], self.view(" --at S001")["graph_hash"])
        self.assertIn("/v2", [f.get("path") for f in self.view(" --at S002")["facts"]])

    def test_dynamic_ambiguous_and_shadowed(self):
        self.capture({"app/page.tsx": """
import type {Ghost} from "./missing"
function Page({submit, fetch}: any) {
  fetch("/fake")
  return <form onSubmit={submit}><Ghost/></form>
}
function submit() { fetch(url, opts) }
function unused(){fetch("https://u:PRIVATE_SENTINEL@example.invalid/jobs?PRIVATE_SENTINEL")}
"""})
        data = self.view()
        facts = data["facts"]
        self.assertFalse(any(f["kind"] == "route" or "target" in f for f in facts))
        self.assertTrue(any(f["kind"] == "event" and f["status"] == "UNKNOWN" for f in facts))
        self.assertNotIn("/fake", json.dumps(data))
        dynamic = next(f for f in facts if f["kind"] == "request" and not f["path"])
        self.assertIsNone(dynamic["method"])
        self.assertIn("method", dynamic["unknown"])
        self.assertIn("path", dynamic["unknown"])
        self.assertFalse(dynamic["linked_to_ui"])
        self.assertIsNone(dynamic["via"])

    def test_pages_axios_and_unreachable_wrapper(self):
        self.capture({"pages/settings/index.tsx": """
import axios from 'axios'
fetch('/preload')
export default function Settings(){return <button onClick={save}/>}
function save(){return axios.patch('/api/settings?key=PRIVATE_SENTINEL', {})}
function other(){return fetch('/unused')}
""", "pages/api/secret.tsx": "export default function server(){return 1}"})
        data = self.view()
        self.assertEqual([f["path"] for f in data["facts"] if f["kind"] == "route"], ["/settings"])
        requests = {f["path"]: f for f in data["facts"] if f["kind"] == "request"}
        self.assertEqual(requests["/api/settings"]["method"], "PATCH")
        self.assertTrue(requests["/api/settings"]["via"])
        self.assertFalse(requests["/unused"]["linked_to_ui"])
        self.assertFalse(requests["/preload"]["linked_to_ui"])

    def test_legacy_graph_and_cache_invalidation(self):
        from test_graph import GraphTests
        self.capture(tickets())
        GraphTests.replace_object(self, "config_hash", lambda p: p["parser"].pop("frontend"))
        GraphTests.replace_object(self, "graph_hash", lambda g: g.pop("frontend"))
        self.assertEqual(self.view("", 1), "FRONTEND_UNAVAILABLE")
        updated = self.invoke("--request", "/update")["data"]
        self.assertEqual(updated["run"]["reason"], "PROFILE_CHANGED")
        self.assertEqual(updated["run"]["metrics"]["reused"], 0)
        self.assertTrue(self.view()["facts"])
        self.assertEqual(self.view(" --at S001", 1), "FRONTEND_UNAVAILABLE")

    def test_broken_evidence_not_silently_ignored(self):
        from test_graph import GraphTests
        self.capture(tickets())
        GraphTests.replace_object(self, "graph_hash", lambda g: g["frontend"][0].update(evidence=["bad"]))
        self.assertEqual(self.view("", 1), "INDEX_CORRUPT")

    def test_pre_release_syntax_cache_is_disposable(self):
        def encode(value):
            return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()

        saved = self.capture(tickets())
        db = self.output / saved["manifest"]["project"] / "index.sqlite"
        with closing(sqlite3.connect(db)) as conn, conn:
            rows = dict(conn.execute("SELECT path,body FROM syntax_cache"))
            file = "web/TicketForm.tsx"
            records = json.loads(rows[file])
            guard, = [f for f in records["frontend"] if f["kind"] == "guard"]
            guard.pop("identifiers")
            rows[file] = encode(records)
            conn.execute("UPDATE syntax_cache SET body=? WHERE path=?", (rows[file], file))
            header = json.loads(conn.execute("SELECT metadata FROM snapshots").fetchone()[0])
            old = ["syntax-cache-1", {p: sha256(b).hexdigest() for p, b in rows.items()}]
            header["syntax_hash"] = sha256(encode(old)).hexdigest()
            raw = encode(header)
            conn.execute("UPDATE snapshots SET metadata=?,checksum=?", (raw, sha256(raw).hexdigest()))
        rebuilt = self.invoke("--request", "/update")["data"]
        self.assertEqual(rebuilt["run"]["reason"], "CACHE_INVALID")
        self.assertEqual(rebuilt["graph"], saved["graph"])
        self.assertEqual(self.view()["facts"], self.view(" --at S001")["facts"])

    def test_routes_inline_handler_and_parameter(self):
        self.capture({"web/routes.tsx": """
import {Route} from "react-router-dom"
function Site(){return <Route path="/edit" element={<Ticket/>}/>}
function Ticket(){return <button onClick={() => send(1)}>Save</button>}
function send(id:number){return fetch(`/tickets/${id}`)}
"""})
        data = self.view()
        names = {n["id"]: n["name"] for n in data["nodes"]}
        facts = {f["kind"]: f for f in data["facts"]}
        self.assertEqual(names[facts["route"]["target"]], "Ticket")
        self.assertEqual(names[facts["event"]["target"]], "send")
        self.assertEqual((facts["request"]["method"], facts["request"]["path"]), ("GET", "/tickets/{param}"))

    def test_invalid_profile_version_and_flags(self):
        self.invoke("--request", "/read")
        self.assertEqual(self.view("", 1), "GRAPH_UNAVAILABLE")
        self.assertEqual(self.view(" --at S999", 1), "SNAPSHOT_NOT_FOUND")
        self.assertEqual(self.view("", 1, "--save-viewer"), "INVALID_ARGUMENT")
        saved = self.capture({"x.ts": "export const a = 1"})
        self.assertEqual(self.view()["facts"], [])
        db = self.output / saved["manifest"]["project"] / "index.sqlite"
        with closing(sqlite3.connect(db)) as conn, conn:
            conn.execute("UPDATE objects SET body=? WHERE digest=?", (b'{}', saved["manifest"]["graph_hash"]))
        self.assertEqual(self.view("", 1), "INDEX_CORRUPT")
