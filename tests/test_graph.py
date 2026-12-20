"""P2.3 graph queries run against the installed copy and an external index."""
from contextlib import closing
import hashlib
import json
import sqlite3
import subprocess
import unittest

from test_structural import StructuralFixture, TS


class GraphTests(StructuralFixture):
    def query(self, operation="", *args, expected=0, code=None):
        result = self.invoke("--request", "/read-codebase graph " + operation,
                             *args, expected=expected, no_site=True)
        self.assertEqual(result["operation"], "graph")
        if code:
            self.assertEqual(result["diagnostics"][0]["code"], code)
            self.assertIsNone(result["data"])
        return result["data"]

    def seed(self):
        self.put("app/store.py", "def load(): return 1\n")
        self.put("app/routes.py", "from .store import load as get\n"
                 "def api():\n    get()\n    return get()\n"
                 "def board(): return api()\n")
        self.put("unused.py", "from app.store import load\n")
        return self.read()["data"]

    def test_missing_inventory_and_no_fallback(self):
        self.query(expected=1, code="NO_BASELINE")
        self.query("--at S099", expected=1, code="SNAPSHOT_NOT_FOUND")
        self.assertFalse(self.output.exists())
        self.put("a.py", "pass")
        self.invoke("--request", "/read")
        self.query(expected=1, code="GRAPH_UNAVAILABLE")
        self.query("export --at S099", expected=1, code="SNAPSHOT_NOT_FOUND")

    def test_callers_require_sites_no_import_only_and_edge_dedup(self):
        data = self.seed()
        self.check_graph(data)
        callers = self.query('callers "load"')
        self.assertEqual(callers["snapshot"], "S001")
        edge, = callers["edges"]
        self.assertEqual(edge["kind"], "calls")
        self.assertEqual({n["name"] for n in callers["nodes"]}, {"load", "api"})
        proofs = [p for p in callers["evidence"] if p.get("role") == "call"]
        self.assertEqual(sorted(p["lines"] for p in proofs), [[3, 3], [4, 4]])
        self.assertTrue(all(p["path"] == "app/routes.py" for p in proofs))
        self.assertEqual(self.query('callers "board"')["edges"], [])

    def test_scope_shadowing_duplicate_names_and_module_alias(self):
        self.put("lib.py", "def go(): pass\n")
        self.put("other.py", "def go(): pass\n")
        self.put("main.py", "from lib import go\nimport lib as api\n"
                 "def ignored(go): return go()\ndef local():\n    def go(): pass\n    go()\n"
                 "def visit(): return api.go()\n")
        self.read()
        results = self.query('search "go"')
        self.assertEqual(len(results["nodes"]), 3)
        self.query('callers "go"', expected=1, code="AMBIGUOUS_SYMBOL")
        self.query('callers "missing"', expected=1, code="SYMBOL_NOT_FOUND")
        callers = self.query('callers "lib.py::go"')
        self.assertEqual({n["name"] for n in callers["nodes"]}, {"visit", "go"})
        local = self.query('callers "local.go"')
        self.assertEqual({n["name"] for n in local["nodes"]}, {"local", "local.go"})

    def test_paths_bound_cycles_neighbors_and_id(self):
        self.put("cycle.py", "def a(): b()\ndef b(): a(); c()\ndef c(): pass\ndef z(): pass")
        self.read()
        path = self.query('path "a" "c" --depth 2')
        names = {n["id"]: n["name"] for n in path["nodes"]}
        self.assertEqual([names[i] for i in path["path"]], ["a", "b", "c"])
        self.assertEqual([e["kind"] for e in path["edges"]], ["calls", "calls"])
        short = self.query('path "a" "c" --depth 1')
        self.assertIsNone(short["path"])
        self.assertTrue(short["truncated"])
        self.assertIsNone(self.query('path "a" "z"')["path"])
        self.assertIsNone(self.query('path "c" "a"')["path"])
        self.assertEqual(len(self.query('path "b" "b"')["path"]), 1)
        near = self.query('neighbors "' + path["path"][1] + '"')
        self.assertEqual(len(near["edges"]), 4)
        self.assertEqual(len({n["id"] for n in near["nodes"]}), 4)

    def test_history_unchanged_no_rescan_and_corrupt_graph(self):
        original = self.seed()
        self.put("app/routes.py", "def api(): pass\n")
        self.read()
        self.put("app/routes.py", "syntax error PRIVATE_SENTINEL")
        db = next(self.output.glob("*/index.sqlite"))
        before = {p: p.read_bytes() for p in self.output.rglob("*") if p.is_file()}
        self.assertFalse(self.query('callers "load"')["edges"])
        old = self.query('callers "load" --at S001')
        self.assertEqual((old["snapshot"], old["active"]), ("S001", "S002"))
        self.assertTrue(old["edges"])
        self.assertEqual(self.query("export --at S001")["graph"], original["graph"])
        self.assertEqual(before, {p: p.read_bytes() for p in self.output.rglob("*") if p.is_file()})
        with closing(sqlite3.connect(db)) as conn, conn:
            conn.execute("UPDATE objects SET body=? WHERE digest=?", (b"{}", original["manifest"]["graph_hash"]))
        self.query("export --at S001", expected=1, code="INDEX_CORRUPT")
        self.assertEqual(self.query()["snapshot"], "S002")

    def test_export_preserves_provenance_and_never_overwrites(self):
        data = self.seed()
        response = self.query("export", "--save-graph")
        saved, = self.output.glob("*/exports/S001/graph.json")
        raw = saved.read_bytes()
        payload = json.loads(raw)
        for key in ("project", "snapshot", "lane", "graph_hash"):
            self.assertEqual(payload[key], data["manifest"][key])
        self.assertEqual(payload["graph"], data["graph"])
        self.assertEqual(response["graph"], data["graph"])
        self.query("export", "--save-graph", expected=1, code="EXPORT_EXISTS")
        self.assertEqual(raw, saved.read_bytes())
        self.assertEqual(self.query()["active"], "S001")
        self.assertFalse(list(self.target.rglob("graph.json")))

    def replace_object(self, key, transform):
        """Simulate older objects or a well-hashed but inconsistent fixture."""
        def encode(obj):
            return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
        db = next(self.output.glob("*/index.sqlite"))
        with closing(sqlite3.connect(db)) as conn, conn:
            metadata = json.loads(conn.execute("SELECT metadata FROM snapshots WHERE id='S001'").fetchone()[0])
            obj = json.loads(conn.execute("SELECT body FROM objects WHERE digest=?", (metadata[key],)).fetchone()[0])
            transform(obj)
            body = encode(obj)
            metadata[key] = hashlib.sha256(body).hexdigest()
            conn.execute("INSERT INTO objects VALUES (?,?)", (metadata[key], body))
            raw = encode(metadata)
            conn.execute("UPDATE snapshots SET metadata=?, checksum=? WHERE id='S001'",
                         (raw, hashlib.sha256(raw).hexdigest()))

    def test_legacy_structural_graph_does_not_invent_call_coverage(self):
        self.put("old.py", "def work(): pass")
        self.read()
        self.replace_object("config_hash", lambda p: p.update(
            resolver="none", parser=dict(extractor="syntax-1", evidence="lines-1", python="ast")))
        self.replace_object("graph_hash", lambda g: g.pop("cycles"))
        self.assertEqual(len(self.query('search "work"')["nodes"]), 1)
        self.assertIn("predates", str(self.query()["limitations"]))
        self.query('callers "work"', expected=1, code="CALLS_UNAVAILABLE")
        self.assertNotIn("cycles", self.query("export")["graph"])

    def test_reject_invalid_object_references_before_export(self):
        self.seed()
        self.replace_object("graph_hash", lambda g: g["edges"][0].update(target="missing"))
        self.query("export", "--save-graph", expected=1, code="INDEX_CORRUPT")
        self.assertFalse(list(self.output.glob("*/exports")))
        self.replace_object("graph_hash", lambda g: g["nodes"][0].update(evidence=["bad"]))
        self.query(expected=1, code="INDEX_CORRUPT")

    def test_cli_preflight_and_empty_structural(self):
        self.put("only.md", "# empty")
        reply = self.invoke("--request", '/read-codebase graph path "from" "to" --depth 2 --at S007', "--check")
        self.assertEqual(reply["data"]["snapshots"], ["S007"])
        self.assertFalse(self.output.exists())
        self.read()
        self.assertEqual(self.query()["nodes"], [])
        self.assertFalse(self.query('search "x"')["matches"])
        self.invoke("--request", "/read", "--save-graph", expected=1)
        self.invoke("--request", "/read-codebase graph export", "--save-reports", expected=1)
        result = subprocess.run(self.cmd + ["--request", "/read-codebase graph export", "--format", "markdown"],
                                capture_output=True, timeout=25)
        self.assertEqual(result.returncode, 1)
        self.assertIn(b"INVALID_ARGUMENT", result.stdout)
        self.assertFalse(result.stderr)

    @unittest.skipUnless(TS, "structural wheels required")
    def test_ts_no_call_from_types_and_uncertain_receivers(self):
        self.put("lib.ts", "export function go(){return 2}")
        self.put("barrel.ts", "export type {go} from './lib';")
        self.put("caller.ts", "import type {go} from './lib'; import {go as indirect} from './barrel';\n"
                 "function bad(){indirect(); return go()}\nfunction hidden(obj: any){return obj.go()}")
        graph = self.read()["data"]["graph"]
        self.assertEqual([i["kind"] for i in graph["unresolved"]], ["calls"] * 3)
        self.assertFalse(self.query('callers "go"')["edges"])

    def test_limits_arguments_and_markdown(self):
        self.seed()
        self.assertTrue(self.query("--limit 1")["truncated"])
        self.assertEqual(len(self.query('search "a" --limit 1')["nodes"]), 1)
        for op in ['search ""', 'callers "x" extra', 'path "a"', 'path "a" "b" --depth 0',
                   'path "a" "b" --depth 13', 'neighbors "x" --depth 1', "export --limit 3",
                   'search "x" --limit 101', 'search "x" --limit 1 --limit 2', "other"]:
            self.query(op, expected=1, code="INVALID_ARGUMENT")
        self.query("", "--save-graph", expected=1, code="INVALID_ARGUMENT")
        proc = subprocess.run(self.cmd + ["--request", '/read-codebase graph callers "load"',
                              "--format", "markdown"], capture_output=True, check=True)
        md = proc.stdout.decode()
        for term in ("S001", "api", "calls", "app/routes.py", "L3"):
            self.assertIn(term, md)

    def test_blank_lines_do_not_change_ids_or_call_links(self):
        first = self.seed()["graph"]
        self.put("app/routes.py", "\n" + (self.target/"app/routes.py").read_text())
        second = self.read()["data"]["graph"]
        for key in ("nodes", "edges"):
            def facts(graph):
                return [{k: v for k, v in item.items() if k != "evidence"} for item in graph[key]]
            self.assertEqual(facts(first), facts(second))
        self.assertNotEqual(first["evidence"], second["evidence"])

    @unittest.skipUnless(TS, "structural wheels required")
    def test_ts_tsx_callers_reexport_shadowing_and_namespace(self):
        self.put("core.ts", "export function load(){ return 1; }")
        self.put("api.ts", "export {load as fetch} from './core';")
        self.put("ui.tsx", "import {fetch as get} from './api'; import * as client from './api';\n"
                 "export const Board = () => <p>{get()}</p>;\n"
                 "function another(){return client.fetch()}\n"
                 "function hidden(get: () => number){return get()}\n"
                 "function unused(){return get}\n")
        self.read()
        result = self.query('callers "load"')
        self.assertEqual({n["name"] for n in result["nodes"]}, {"Board", "another", "load"})
        self.assertEqual(len(result["edges"]), 2)
        self.assertIn("api.ts", [p["path"] for p in result["evidence"]])


if __name__ == "__main__":
    unittest.main()
