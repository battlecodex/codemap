"""P2.1. Synthetic sources, no execution of project files."""
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills/read-codebase"
TS = all(importlib.util.find_spec(p) for p in ("tree_sitter", "tree_sitter_typescript"))


class StructuralFixture(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(dir=ROOT, prefix="structure Ω ")
        self.addCleanup(temp.cleanup)
        base = Path(temp.name)
        self.target = base / "sample"
        self.target.mkdir()
        self.output = base / "external"
        copy = shutil.copytree(SKILL, base / "skill")
        self.cmd = [sys.executable, "-I", "-B", str(copy / "scripts/read_codebase.py"),
                    "--root", str(self.target), "--output", str(self.output)]

    def put(self, file, text):
        path = self.target / file
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf8"))
        return path

    def invoke(self, *args, expected=0, no_site=False):
        cmd = self.cmd.copy()
        if no_site:
            cmd.insert(1, "-S")
        result = subprocess.run(cmd + list(args), cwd=self.target, capture_output=True, timeout=25)
        self.assertEqual(result.returncode, expected, result)
        self.assertFalse(result.stderr, result.stderr)
        self.assertNotIn(b"PRIVATE_SENTINEL", result.stdout)
        return json.loads(result.stdout)

    def read(self, *args, **kwargs):
        return self.invoke("--request", "/read", "--profile", "structural", *args, **kwargs)

    def check_graph(self, data):
        graph = data["graph"]
        m = data["manifest"]
        self.assertEqual(m["profile"]["depth"], "structural")
        self.assertEqual(m["graph_hash"], hashlib.sha256(json.dumps(
            graph, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest())
        ids = [x["id"] for x in graph["nodes"]]
        self.assertEqual(ids, sorted(set(ids)))
        evidence = {item["id"]: item for item in graph["evidence"]}
        self.assertEqual(len(evidence), len(graph["evidence"]))
        for item in evidence.values():
            raw = (self.target / item["path"]).read_bytes()
            self.assertEqual(item["hash"], hashlib.sha256(raw).hexdigest())
            start, end = item["lines"]
            self.assertTrue(1 <= start <= end <= max(1, len(raw.splitlines())), item)
        for group in ("nodes", "edges", "imports", "exports", "unresolved"):
            for item in graph[group]:
                self.assertTrue(item["evidence"])
                self.assertTrue(set(item["evidence"]) <= evidence.keys())
                if "source" in item:
                    self.assertIn(item["source"], ids)
        triples = [(e["source"], e["kind"], e["target"]) for e in graph["edges"]]
        self.assertEqual(triples, sorted(set(triples)))
        for edge in graph["edges"]:
            self.assertIn(edge["target"], ids)
            self.assertIn(edge["kind"], ("declares", "imports", "reexports", "calls"))
            self.assertEqual(edge["evidence"], sorted(set(edge["evidence"])))
        return graph, evidence


class StructuralTests(StructuralFixture):
    def test_python_scope_imports_exports_and_hash(self):
        text = ("\ufefffrom .store import (\r\n    fetch as get,\r\n)\r\nimport os.path, sys as system\r\n"
                "__all__ = ['Board', 'get']\r\nclass Board:\r\n    async def café(self):\r\n"
                "        def inner(): return get()\r\n        return inner()\r\n"
                "raise Exception('PRIVATE_SENTINEL')\r\n")
        self.put("api/board.py", text)
        self.put("api/other.py", "class Board: pass\n_private = 2\n")
        self.put("empty.py", "")
        self.put("note.md", "# PRIVATE_SENTINEL")
        self.put(".env", "PRIVATE_SENTINEL")
        data = self.read(no_site=True)["data"]
        g, ev = self.check_graph(data)
        self.assertEqual(data["analysis"]["unsupported"], {"Markdown": 1})
        self.assertEqual(data["analysis"]["parsed"], 3)
        self.assertEqual(sum(n["kind"] == "module" for n in g["nodes"]), 3)
        self.assertEqual(sum(n["name"] == "Board" for n in g["nodes"]), 2)
        self.assertIn("Board.café.inner", [n["name"] for n in g["nodes"]])
        imp = next(i for i in g["imports"] if i["module"] == ".store")
        self.assertEqual((imp["name"], imp["alias"]), ("fetch", "get"))
        self.assertEqual(ev[imp["evidence"][0]]["lines"], [1, 3])
        self.assertEqual({x["module"] for x in g["imports"]}, {"sys", "os.path", ".store"})
        self.assertEqual({e["alias"] for e in g["exports"] if e["status"] == "EXTRACTED"}, {"Board", "get"})
        self.assertNotIn("_private", [e["alias"] for e in g["exports"]])
        self.assertNotIn("PRIVATE_SENTINEL", str(data))

    def test_dynamic_python_exports_are_not_fabricated(self):
        self.put("pkg/__init__.py", "from .helpers import *\n__all__ = build_exports()\nvalue = 1\n")
        g, _ = self.check_graph(self.read()["data"])
        self.assertFalse(g["exports"])
        self.assertIn("dynamic_exports", {u["reason"] for u in g["unresolved"]})

    def test_profile_switch_and_unsupported_only(self):
        self.put("styles.css", "p { color: red }")
        inventory = self.invoke("--request", "/read", "--profile", "inventory")["data"]
        self.assertNotIn("graph", inventory)
        data = self.read()["data"]
        self.assertEqual(data["summary"], "profile_changed")
        self.assertIsNone(data["changes"])
        self.assertEqual(data["analysis"], dict(parsed=0, errors=[], unsupported={"CSS": 1}))
        self.assertFalse(any(self.check_graph(data)[0].values()))
        self.assertEqual(self.invoke("--request", "/read")["data"]["summary"], "profile_changed")

    def test_python_static_and_mutated_all_and_stub(self):
        self.put("api.pyi", "class Client: ...\n__all__ = ('Client',)\n__all__.append('dynamic')\n")
        self.put("types.py", "from typing import Any\nclass Service: pass\n")
        graph, _ = self.check_graph(self.read(no_site=True)["data"])
        self.assertEqual({e["alias"] for e in graph["exports"]}, {"Any", "Service"})
        self.assertTrue(all(e["status"] == "INFERRED" and e["reason"] for e in graph["exports"]))
        self.assertIn("dynamic_exports", {u["reason"] for u in graph["unresolved"]})

    def test_stable_ids_after_blank_line_and_repeated_read(self):
        path = self.put("x.py", "def go():\n    pass\n")
        first = self.read()["data"]
        second = self.read()["data"]
        self.assertEqual(first["manifest"]["graph_hash"], second["manifest"]["graph_hash"])
        path.write_bytes(b"\n" + path.read_bytes())
        shifted = self.read()["data"]
        self.assertEqual([n["id"] for n in first["graph"]["nodes"]], [n["id"] for n in shifted["graph"]["nodes"]])
        self.assertNotEqual(first["manifest"]["graph_hash"], shifted["manifest"]["graph_hash"])
        self.assertIn([2, 3], [e["lines"] for e in shifted["graph"]["evidence"]])

    def test_parse_error_keeps_active_and_sanitizes_diagnostics(self):
        self.put("good.py", "def valid(): pass")
        self.read()
        self.put("bad.py", "x = 1\nif PRIVATE_SENTINEL\n")
        result = self.read("--save-reports", expected=2)
        self.assertEqual(result["diagnostics"][0]["code"], "PARSE_ERROR")
        data = result["data"]
        self.assertEqual(data["analysis"]["errors"][0]["line"], 2)
        self.assertEqual(data["analysis"]["errors"][0]["path"], "bad.py")
        self.assertIsNone(data["run"]["snapshot"])
        self.assertNotIn("graph", data)
        self.assertEqual(data["run"]["active"], "S001")
        self.assertFalse(list(self.output.glob("*/reports/S002")))
        self.assertEqual(self.invoke("--request", "/read-codebase status")["data"]["active"], "S001")

    def test_p1_compatibility_and_missing_binding(self):
        self.put("web.ts", "export const x = 1")
        previous = self.invoke("--request", "/read", no_site=True)["data"]
        self.assertEqual(previous["manifest"]["profile"]["depth"], "inventory")
        self.assertNotIn("graph", previous)
        failure = self.read(no_site=True, expected=2)
        self.assertEqual(failure["diagnostics"][0]["code"], "PARSER_UNAVAILABLE")
        self.assertEqual(failure["data"]["run"]["active"], "S001")
        for mode in ("quick", "status"):
            self.invoke("--request", "/read-codebase " + mode, no_site=True)
            self.invoke("--request", "/read-codebase " + mode, "--profile", "structural", expected=1)
        self.invoke("--inventory", "--profile", "structural", expected=1)
        self.invoke("--request", "/read", "--profile", "other", expected=1)
        self.invoke("--request", "/read", "--profile", "inventory", "--profile", "structural", expected=1)

    @unittest.skipUnless(TS, "structural wheels required")
    def test_ts_tsx_syntax_and_persistence(self):
        self.put("lib.ts", "export interface Item { title:string }\nexport type Id = string\n"
                 "export const identity = <T>(v:T): T => v\nexport class Repo { load(){} }\n")
        self.put("web/Board.tsx", "\ufeffimport React, {type FC, useState as state} from 'react';\r\n"
                 "import type {Item} from '../lib';\r\nimport './style.css';\r\n"
                 "export default function Écran(){return <p>PRIVATE_SENTINEL</p>}\r\n")
        self.put("index.ts", "export {default as Board} from './web/Board'\n"
                 "export * from './lib'\nexport * as all from './lib'\n")
        self.put("client.js", "throw new Error('PRIVATE_SENTINEL')")
        self.put("skip.ts", "broken(")
        self.put(".gitignore", "skip.ts\n")
        data = self.read("--save-reports")["data"]
        g, ev = self.check_graph(data)
        self.assertEqual(data["analysis"]["unsupported"], {"JavaScript": 1})
        self.assertEqual(data["analysis"]["parsed"], 3)
        symbols = {n["name"]: n for n in g["nodes"]}
        for name in ("Item", "Id", "identity", "Repo", "Repo.load", "Écran"):
            self.assertIn(name, symbols)
        self.assertEqual(ev[symbols["Écran"]["evidence"][0]]["lines"], [4, 4])
        bindings = {(i["name"], i["alias"], i["type_only"]) for i in g["imports"]}
        self.assertTrue({("FC", "FC", True), ("useState", "state", False),
                         ("default", "React", False), ("Item", "Item", True), (None, None, False)} <= bindings)
        exports = {(e["name"], e["alias"]) for e in g["exports"]}
        self.assertTrue({("Écran", "default"), ("default", "Board"), ("*", "*"), ("*", "all")} <= exports)
        self.assertTrue(g["unresolved"])
        with closing(sqlite3.connect(next(self.output.glob("*/index.sqlite")))) as db:
            body, = db.execute("SELECT body FROM objects WHERE digest=?", (data["manifest"]["graph_hash"],)).fetchone()
        self.assertEqual(json.loads(body), g)
        md = next(self.output.glob("*/reports/S001/INDEX.md")).read_text(encoding="utf8")
        self.assertIn("Écran", md)
        self.assertNotIn("Inventory only", md)
        self.assertNotIn("PRIVATE_SENTINEL", md)
        status = self.invoke("--request", "/read-codebase status", no_site=True)["data"]
        self.assertEqual(status["profile"], "structural")
        self.assertEqual(status["active"], "S001")

    @unittest.skipUnless(TS, "structural wheels required")
    def test_ts_special_imports_and_redaction(self):
        self.put("io.mts", "import * as fs from 'node:fs';\n"
                 "import 'https://user:PRIVATE_SENTINEL@example.invalid/path';\n"
                 "export const {id: key, title} = obj;\nconst lazy = import('./PRIVATE_SENTINEL');\n")
        self.put("api.cts", "import other = require('./other');\nexport type {Item as Row} from './model';")
        self.put("types.d.ts", "export declare function first(x: number): string;")
        data = self.read("--save-reports")["data"]
        graph, _ = self.check_graph(data)
        self.assertEqual({(i["module"], i["alias"]) for i in graph["imports"]},
                         {("node:fs", "fs"), ("./other", "other")})
        self.assertTrue({"dynamic_import", "non_static_or_redacted"} <= {i["reason"] for i in graph["unresolved"]})
        self.assertEqual({e["alias"] for e in graph["exports"]}, {"key", "title", "Row", "first"})
        self.assertTrue(next(e for e in graph["exports"] if e["alias"] == "Row")["type_only"])
        for path in self.output.rglob("*"):
            if path.is_file():
                self.assertNotIn(b"PRIVATE_SENTINEL", path.read_bytes())

    @unittest.skipUnless(TS, "structural wheels required")
    def test_ts_syntax_errors_no_partial_graph(self):
        self.put("broken.ts", "export const missing = ;")
        self.put("broken.tsx", "export const Board = () => <p>")
        r = self.read(expected=2)
        self.assertEqual({i["path"] for i in r["data"]["analysis"]["errors"]}, {"broken.ts", "broken.tsx"})
        self.assertIsNone(r["data"]["run"]["active"])
        self.assertNotIn("graph", r["data"])


    @unittest.skipUnless(TS, "structural wheels required")
    def test_tsx_literal_ampersands_keep_source_evidence(self):
        self.put("Panel.tsx",
                 'function load() { return 1 }\n'
                 'export function Panel() { return <section>\n'
                 '<a href="https://example.invalid/?a=1&size=12;20&mode=small">Café & Tea</a>\n'
                 '<p>Fish &amp; Chips</p><b>{load()}</b>\n'
                 '</section> }\n')
        initial = self.read()["data"]
        graph, proofs = self.check_graph(initial)
        self.assertEqual([e["kind"] for e in graph["edges"]].count("calls"), 1)
        self.assertTrue(any(p.get("role") == "call" and p["lines"] == [4, 4] for p in proofs.values()))
        updated = self.invoke("--request", "/update")["data"]
        self.assertEqual(updated["run"]["metrics"]["parsed"], 0)
        self.assertEqual(updated["graph"], graph)

    @unittest.skipUnless(TS, "structural wheels required")
    def test_tsx_ampersand_does_not_hide_invalid_expressions(self):
        self.put("bad.tsx", "export const View = () => <p>One & Two {flag &}</p>")
        self.put("unfinished.tsx", "export const View = () => <a href=\"x?a=1&b=2\">One & Two")
        self.put("bad.ts", "export const flag = ready & ;")
        reply = self.read(expected=2)
        self.assertEqual(reply["diagnostics"][0]["code"], "PARSE_ERROR")
        self.assertEqual({i["path"] for i in reply["data"]["analysis"]["errors"]},
                         {"bad.tsx", "unfinished.tsx", "bad.ts"})
        self.assertNotIn("graph", reply["data"])


if __name__ == "__main__":
    unittest.main()
