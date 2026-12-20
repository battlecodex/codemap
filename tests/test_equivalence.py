"""P3.4. Compare explicit, identical profiles at every mutation including no-op."""
from copy import deepcopy
import importlib.util
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from equivalence import ROOT, compare, digest, pair, state
from ticket_fixture import ticket_sources

TS = all(importlib.util.find_spec(p) for p in ("tree_sitter", "tree_sitter_typescript"))


class EquivalenceTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory(dir=ROOT, prefix="equivalence Ω ")
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.root = self.base / "sample"
        self.root.mkdir()
        self.history = self.base / "history"
        self.records = []

    def put(self, name, source):
        path = self.root / name
        path.parent.mkdir(exist_ok=True, parents=True)
        if not path.exists() or path.read_bytes() != source.encode():
            path.write_bytes(source.encode())
        return path

    def tickets(self, stage):
        for name, text in ticket_sources(stage).items():
            self.put(name, text)

    def check(self, name, parsed, mode="incremental", reason=None, profile="structural"):
        number = len(self.records) + 1
        data = pair(self.root, self.history, self.base / f"clean-{number}", profile)
        run, graph = data["run"], data["graph"]
        self.assertEqual(run["actual"], mode, name)
        self.assertEqual(run["reason"], reason, name)
        self.assertEqual(run["metrics"]["parsed"], parsed, name)
        self.assertEqual(run["snapshot"], f"S{number:03d}")
        self.assertEqual(data["manifest"]["parent"], f"S{number-1:03d}" if number > 1 else None)
        reused = run["metrics"].get("reused", 0)
        if profile == "structural":
            self.assertEqual(data["analysis"]["parsed"], parsed + reused)
        self.records.append(dict(case=name, mode=mode, fallback=reason, files=len(data["manifest"]["files"]),
                                 parsed=parsed, reused=reused, profile=profile,
                                 **{k: len(graph.get(k, [])) for k in
                                    ("nodes", "edges", "evidence", "unresolved", "cycles")}))
        return data

    @unittest.skipUnless(TS, "needs TypeScript parser")
    def test_ticket_sequence(self):
        self.tickets("A")
        self.check("H01 A", 5, "full", "NO_BASELINE")
        self.tickets("B")
        self.check("H02 A to B", 2)
        self.tickets("C")
        c = self.check("H03 B to C via update", 3)
        again = self.check("H04 C to C", 0, "reuse")
        self.assertEqual(c["graph"], again["graph"])
        self.assertEqual(c["manifest"]["graph_hash"], again["manifest"]["graph_hash"])

    @unittest.skipUnless(TS, "needs TypeScript parser")
    def test_same_size_mtime(self):
        self.tickets("A")
        a = self.check("H05 A", 5, "full", "NO_BASELINE")
        path = self.root / "service/routes.py"
        old = path.stat()
        path.write_bytes(path.read_bytes().replace(b'"items"', b'"other"'))
        os.utime(path, ns=(old.st_atime_ns, old.st_mtime_ns))
        self.assertEqual((path.stat().st_size, path.stat().st_mtime_ns), (old.st_size, old.st_mtime_ns))
        b = self.check("H05 same size and mtime", 1)
        self.assertEqual(b["delta"]["modified"], ["service/routes.py"])
        self.assertNotEqual(a["manifest"]["manifest_hash"], b["manifest"]["manifest_hash"])

    @unittest.skipUnless(TS, "needs TypeScript parser")
    def test_move_delete_recreate(self):
        self.tickets("A")
        self.check("H06 A", 5, "full", "NO_BASELINE")
        repo = self.root / "service/repo.py"
        (self.root / "service/store.py").rename(repo)
        routes = self.root / "service/routes.py"
        routes.write_bytes(routes.read_bytes().replace(b"from .store", b"from .repo"))
        moved = self.check("H06 rename", 2)
        self.assertEqual(moved["delta"]["renamed"], [dict(before="service/store.py", after="service/repo.py")])
        content = repo.read_bytes()
        repo.unlink()
        missing = self.check("H06 delete", 0)
        self.assertIn("missing_module", {u["reason"] for u in missing["graph"]["unresolved"]})
        self.assertNotIn("service/repo.py", {p["path"] for p in missing["graph"]["evidence"]})
        repo.write_bytes(content)
        back = self.check("H06 restore", 1)
        self.assertEqual(back["graph"], moved["graph"])

    @unittest.skipUnless(TS, "needs TypeScript parser")
    def test_alias_and_reexport(self):
        self.put("web/view.tsx", "import { render } from '@ui'; export function View(){return render()}")
        self.put("web/index.ts", "export {render} from './button'")
        self.put("web/button.ts", "export function render(){return 1}")
        self.put("web/other.ts", "export function render(){return 2}")
        self.put("tsconfig.json", '{"compilerOptions":{"paths":{"@ui":["./web/index"]}}}')
        a = self.check("H07 TS alias", 4, "full", "NO_BASELINE")
        self.put("web/index.ts", "export {render} from './other'")
        b = self.check("H07 redirect re-export", 1)
        def callee(data):
            graph = data["graph"]
            modules = {n["id"]: n["module"] for n in graph["nodes"]}
            return [modules[e["target"]] for e in graph["edges"] if e["kind"] == "calls"]
        self.assertEqual(callee(a), ["web/button.ts"])
        self.assertEqual(callee(b), ["web/other.ts"])
        self.put("tsconfig.json", '{"compilerOptions":{"paths":{"@ui":["./web/button"]}}}')
        c = self.check("H07 resolver settings", 4, "full", "GLOBAL_CHANGE")
        self.assertEqual(callee(c), ["web/button.ts"])
        self.assertIsNone(c["delta"])

    @unittest.skipUnless(TS, "needs TypeScript parser")
    def test_ignore_scope(self):
        self.tickets("A")
        a = self.check("H10 A", 5, "full", "NO_BASELINE")
        ignore = self.put(".read-codebaseignore", "service/store.py\n")
        hidden = self.check("H10 ignore", 4, "full", "PROFILE_CHANGED")
        self.assertIsNone(hidden["delta"])
        self.assertEqual(len(hidden["manifest"]["files"]), 4)
        ignore.unlink()
        back = self.check("H10 restore scope", 5, "full", "PROFILE_CHANGED")
        self.assertEqual(back["graph"], a["graph"])

    @unittest.skipUnless(TS, "needs TypeScript parser")
    def test_revert(self):
        self.tickets("A")
        a = self.check("H11 A", 5, "full", "NO_BASELINE")
        self.tickets("B")
        self.check("H11 add policy", 2)
        self.tickets("A")
        (self.root / "service/policy.py").unlink()
        back = self.check("H11 remove policy", 1)
        self.assertEqual(a["manifest"]["manifest_hash"], back["manifest"]["manifest_hash"])
        self.assertEqual(a["graph"], back["graph"])

    @unittest.skipUnless(TS, "needs TypeScript parser")
    def test_missing_then_cycle(self):
        self.tickets("A")
        self.check("H12 A", 5, "full", "NO_BASELINE")
        routes = self.root / "service/routes.py"
        routes.write_bytes(b"from .helper import help_me\n" + routes.read_bytes())
        missing = self.check("H12 missing helper", 1)
        self.assertIn("missing_module", {u["reason"] for u in missing["graph"]["unresolved"]})
        self.put("service/helper.py", "from .routes import list_tickets\ndef help_me(): pass\n")
        resolved = self.check("H12 resolve and cycle", 1)
        self.assertNotIn("missing_module", {u["reason"] for u in resolved["graph"]["unresolved"]})
        self.assertEqual(len(resolved["graph"]["cycles"]), 1)
        self.put("service/helper.py", "def help_me(): pass\n")
        self.assertEqual(self.check("H12 break cycle", 1)["graph"]["cycles"], [])

    def test_inventory_and_profile(self):
        self.put("sample.py", "def new(): pass\n")
        self.put("guide.md", "# Test\n")
        self.check("inventory baseline", 2, "full", "NO_BASELINE", "inventory")
        self.put("guide.md", "# Next\n")
        self.check("inventory edit", 1, profile="inventory")
        self.check("inventory unchanged", 0, "reuse", profile="inventory")
        self.check("inventory to structural", 1, "full", "PROFILE_CHANGED")
        self.check("structural to inventory", 2, "full", "PROFILE_CHANGED", "inventory")

    def test_evidence_and_negative_controls(self):
        self.put("lib.py", "def run(): pass\n")
        self.put("main.py", "from lib import run\nrun()\n")
        initial = self.check("proof baseline", 2, "full", "NO_BASELINE")
        self.put("lib.py", "\n\ndef run(): pass\n")
        changed = self.check("proof line shift", 1)
        inputs = state(self.root)
        meta = deepcopy(changed)
        meta["run"].update(run="another", metrics={"ms": 9999}, utc="later")
        meta["manifest"].update(project="other", run="another", snapshot="S999", parent=None)
        meta["narrative"] = "different"
        compare(meta, changed, inputs)

        stale = deepcopy(changed)
        stale["graph"]["evidence"] = initial["graph"]["evidence"]
        stale["manifest"]["graph_hash"] = digest(stale["graph"])
        with self.assertRaisesRegex(AssertionError, "graph.evidence"):
            compare(stale, changed, inputs)
        self.put("main.py", "import lib\n")
        removed = self.check("proof remove call", 1)
        extra = deepcopy(removed)
        extra["graph"]["edges"].append(next(e for e in changed["graph"]["edges"] if e["kind"] == "calls"))
        extra["manifest"]["graph_hash"] = digest(extra["graph"])
        with self.assertRaisesRegex(AssertionError, "graph.edges"):
            compare(extra, removed, state(self.root))
        for field in ("coverage", "analysis", "manifest_hash", "config_hash", "graph_hash"):
            bad = deepcopy(removed)
            (bad["manifest"] if field.endswith("_hash") else bad)[field] = None
            with self.assertRaisesRegex(AssertionError, field):
                compare(bad, removed, state(self.root))
        for field in ("cycles", "unresolved", "nodes", "imports", "exports"):
            bad = deepcopy(removed)
            bad["graph"][field].append({})
            bad["manifest"]["graph_hash"] = digest(bad["graph"])
            with self.assertRaisesRegex(AssertionError, "graph." + field):
                compare(bad, removed, state(self.root))
        with self.assertRaisesRegex(AssertionError, "fresh and separate"):
            pair(self.root, self.history, self.base / "clean-1", "structural")


if __name__ == "__main__":
    unittest.main()
