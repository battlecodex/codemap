"""Black-box checks for both representations of the same saved graph."""
from contextlib import closing
import re
import sqlite3
import subprocess
import unittest

from test_operations import state
from test_structural import StructuralFixture, TS
from ticket_fixture import ticket_sources


class ArchitectureTests(StructuralFixture):
    def architecture(self, suffix="", error=None):
        result = self.invoke("--request", "/read-codebase architecture" + suffix,
                             expected=1 if error else 0, no_site=True)
        self.assertEqual(result["operation"], "architecture")
        if error:
            self.assertEqual(result["diagnostics"][0]["code"], error)
            self.assertIsNone(result["data"])
        return result["data"]

    def markdown(self, suffix=""):
        command = self.cmd.copy()
        command.insert(1, "-S")
        result = subprocess.run(command + ["--request", "/read-codebase architecture" + suffix,
                                           "--format", "markdown"], cwd=self.target,
                                check=True, capture_output=True, timeout=25)
        return result.stdout.decode("utf-8")

    def test_no_scan_or_substitution(self):
        self.architecture(error="NO_BASELINE")
        self.assertFalse(self.output.exists())
        self.put("a.py", "pass")
        self.invoke("--request", "/read")
        self.architecture(error="GRAPH_UNAVAILABLE")
        self.architecture(" --at S099", "SNAPSHOT_NOT_FOUND")
        for args in (("--save-reports",), ("--save-graph",), ("--profile", "structural")):
            self.invoke("--request", "/read-codebase architecture", *args, expected=1)
        self.read()
        self.architecture(" --at S001", "GRAPH_UNAVAILABLE")

    def test_direction_grouping_proof_and_history(self):
        path = self.put("domain/store.py", "def load(): return 1\n")
        self.put("api.py", "from domain.store import load\ndef route(): return load()\n")
        self.put("domain/empty.py", "pass")
        old = self.read()["data"]
        path.unlink()
        self.invoke("--request", "/update")
        self.put("api.py", "PRIVATE_SENTINEL(")
        before = state(self.target), state(self.output)
        now = self.architecture()
        self.assertFalse(now["views"]["modules"]["links"])
        self.assertGreater(now["totals"]["unresolved"], 0)
        d = self.architecture(" --at S001")
        self.assertEqual((d["snapshot"], d["active"]), ("S001", "S002"))
        self.assertEqual(d["graph_hash"], old["manifest"]["graph_hash"])
        proofs = {p["id"]: p for p in d["evidence"]}
        self.assertTrue(all(p in old["graph"]["evidence"] for p in proofs.values()))
        for key, pair in (("system", (".", "domain/")), ("modules", ("api.py", "domain/store.py"))):
            view = d["views"][key]
            names = {n["id"]: n["path"] for n in view["nodes"]}
            edge, = view["links"]
            self.assertEqual((names[edge["source"]], names[edge["target"]]), pair)
            self.assertEqual(edge["counts"], {"imports": 1, "calls": 1})
            self.assertEqual(edge["status"], "INFERRED")
            site = proofs[edge["examples"]["calls"]]
            self.assertEqual((site["path"], site["lines"], site["role"]), ("api.py", [2, 2], "call"))
        self.assertEqual(len(d["views"]["modules"]["nodes"]), 3)
        md = self.markdown(" --at S001")
        self.assertIn("S001", md)
        self.assertIn("api.py", md)
        self.assertIn("L2", md)
        self.assertEqual((state(self.target), state(self.output)), before)

    def test_cycle_internal_isolated_unresolved_and_exact_parity(self):
        self.put("app/one.py", "from .two import b\ndef a(): return b()\n")
        self.put("app/two.py", "from .one import a\ndef b(): return a()\n")
        self.put("spare.py", "import missing\n")
        self.read()
        data = self.architecture()
        system, modules = (data["views"][k] for k in ("system", "modules"))
        self.assertFalse(system["links"])
        self.assertEqual(next(n["internal"] for n in system["nodes"] if n["path"] == "app/"), 4)
        self.assertEqual(len(modules["links"]), 2)
        self.assertEqual(next(n["unresolved"] for n in modules["nodes"] if n["path"] == "spare.py"), 1)
        self.assert_parity(data)

    def test_selected_branch_and_active_branch_stay_distinct(self):
        head = self.put(".git/HEAD", "ref: refs/heads/main\n")
        self.put("before.py", "pass")
        self.read()
        head.write_bytes(b"ref: refs/heads/other\n")
        self.architecture(error="NO_BASELINE")
        self.put("added.py", "pass")
        self.read()
        data = self.architecture(" --at S001")
        self.assertEqual((data["lane"], data["current_lane"]), ("branch/main", "branch/other"))
        self.assertEqual((data["snapshot"], data["active"]), ("S001", "S002"))
        md = self.markdown(" --at S001")
        self.assertIn("S001 on `branch/main`", md)
        self.assertIn("`branch/other` · S002", md)
        self.assertNotIn("added.py", md)

    @unittest.skipUnless(TS, "needs TypeScript parser")
    def test_reexport_keeps_directed_final_target(self):
        self.put("core/db.ts", "export function read(){ return 1 }")
        self.put("api/index.ts", "export {read} from '../core/db'")
        self.put("web/page.ts", "import {read} from '../api/index'; read()")
        self.read()
        view = self.architecture()["views"]["system"]
        names = {n["id"]: n["path"] for n in view["nodes"]}
        links = {(names[e["source"]], names[e["target"]]): e["counts"] for e in view["links"]}
        self.assertEqual(links, {("api/", "core/"): {"reexports": 1},
                                 ("web/", "core/"): {"imports": 1, "calls": 1}})

    def assert_parity(self, data):
        md = self.markdown()
        self.assertEqual(md.count("```mermaid"), 2)
        for view in data["views"].values():
            chart = view["mermaid"]
            self.assertIn("```mermaid\n" + chart + "\n```", md)
            self.assertIn(view["table"], md)
            nodes = re.findall(r'^  (\w+)\["([^"]+)"\]$', chart, re.M)
            links = re.findall(r'^  (\w+) -->\|"([^"]+)"\| (\w+)$', chart, re.M)
            self.assertEqual(nodes, [(n["id"], n["label"]) for n in view["nodes"]])
            self.assertEqual(links, [(e["source"], e["label"], e["target"]) for e in view["links"]])
            rows = [line.split(" | ") for line in view["table"].splitlines() if line.startswith("| ")]
            for key, label in nodes:
                self.assertTrue(any(row[:2] == ["| " + key, "`" + label + "`"] for row in rows))
            for src, label, dst in links:
                self.assertTrue(any(row[:3] == ["| " + src, dst, "`" + label + "`"] for row in rows))

    def test_unsafe_label_cannot_inject_chart_or_markdown(self):
        name = "Ω]```%%{init}#quot;!![x](link).py"
        self.put(name, "pass")
        self.read()
        d = self.architecture()
        self.assertEqual(d["views"]["modules"]["nodes"][0]["path"], name)
        self.assert_parity(d)
        md = self.markdown()
        for bad in ("%%", "#quot;", "![", "](link)", "```%"):
            self.assertNotIn(bad, md)
        self.assertIn("Ω", md)

    def test_empty_structural_and_corrupt_object(self):
        d = self.read()["data"]
        for view in self.architecture()["views"].values():
            self.assertEqual((view["nodes"], view["links"], view["mermaid"]), ([], [], None))
        self.assertNotIn("```mermaid", self.markdown())
        with closing(sqlite3.connect(next(self.output.glob("*/index.sqlite")))) as db, db:
            db.execute("UPDATE objects SET body=? WHERE digest=?", (b"{}", d["manifest"]["graph_hash"]))
        self.architecture(error="INDEX_CORRUPT")

    def test_bounded_dense_deterministic(self):
        for i in range(32):
            self.put(f"m{i}.py", "".join(f"import m{j}\n" for j in range(6) if i != j))
        self.read()
        first = self.architecture()
        self.assertEqual(self.architecture(), first)
        view = first["views"]["modules"]
        self.assertTrue(first["truncated"] and view["truncated"])
        self.assertEqual(view["totals"], {"nodes": 32, "links": 186})
        self.assertEqual((len(view["nodes"]), len(view["links"])), (30, 60))
        ids = {n["id"] for n in view["nodes"]}
        self.assertTrue(all({e["source"], e["target"]} <= ids for e in view["links"]))
        self.assertIn("30 of 32", self.markdown())
        self.assert_parity(first)

    @unittest.skipUnless(TS, "needs TypeScript parser")
    def test_tickets_do_not_invent_http_or_broker_edges(self):
        for name, source in ticket_sources("C").items():
            self.put(name, source)
        self.read()
        d = self.architecture()
        system = d["views"]["system"]
        self.assertEqual({n["path"] for n in system["nodes"]}, {"service/", "web/", "worker/"})
        self.assertFalse(system["links"])
        self.assert_parity(d)


if __name__ == "__main__":
    unittest.main()
