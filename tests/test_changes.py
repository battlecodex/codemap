"""P3.2. Only the internal update path may reuse verified syntax."""
from contextlib import closing
import os
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills/read-codebase/scripts"))
import baseline
import changes
import snapshot_store as store
import reports
import python_structure
from test_structural import TS


class Changes(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory(dir=ROOT, prefix="changes Ω ")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "input"
        self.root.mkdir()
        self.output = self.root.parent / "history"
        self.db = self.output / store.project_id(self.root.resolve()) / "index.sqlite"

    def put(self, name, text):
        path = self.root / name
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_bytes(text.encode())
        return path

    def scan(self, request="update", structural=True, output=None):
        result = baseline.create(self.root, output or self.output, requested=request, structural=structural)
        self.assertEqual(result["status"], "ok", result["diagnostics"])
        return result["data"]

    def same_as_clean(self, result):
        clean = self.scan("read", output=self.root.parent / "clean" / result["run"]["snapshot"])
        for k in ("graph", "analysis", "coverage"):
            self.assertEqual(result[k], clean[k])
        for k in ("files", "profile", "graph_hash", "manifest_hash", "config_hash"):
            self.assertEqual(result["manifest"][k], clean["manifest"][k])

    def test_same_size_mtime_and_forced_read(self):
        changed = self.put("a.py", "def one(): pass")
        self.put("b.py", "from a import one\none()")
        self.put("isolated.py", "def one(): pass")
        initial = self.scan("read")
        stamp = changed.stat()
        changed.write_bytes(b"def two(): pass")
        os.utime(changed, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
        with patch.object(python_structure, "extract", wraps=python_structure.extract) as extract:
            result = self.scan()
            self.assertEqual(extract.call_count, 1)
            self.assertEqual(result["run"]["actual"], "incremental")
            self.assertEqual(result["run"]["metrics"]["parsed"], 1)
            self.assertEqual(result["delta"]["modified"], ["a.py"])
            self.assertEqual(result["delta"]["affected"], ["b.py"])
            self.assertNotEqual(initial["manifest"]["graph_hash"], result["manifest"]["graph_hash"])
            again = self.scan()
            self.assertEqual(again["run"]["actual"], "reuse")
            self.assertEqual(again["run"]["metrics"]["parsed"], 0)
            self.assertEqual(extract.call_count, 1)
            forced = self.scan("read")
            self.assertEqual(extract.call_count, 4)
            self.assertEqual(forced["run"]["actual"], "full")
            self.assertEqual(result["graph"], forced["graph"])
        self.same_as_clean(result)

    def test_unique_rename_and_ambiguous_content(self):
        self.put("old.py", "def work(): pass")
        self.put("main.py", "import old")
        self.put("one.py", "# identical")
        self.put("stay.py", "# identical")
        self.scan("read")
        (self.root / "old.py").rename(self.root / "new.py")
        (self.root / "one.py").rename(self.root / "two.py")
        result = self.scan()
        d = result["delta"]
        self.assertEqual(d["renamed"], [{"before": "old.py", "after": "new.py"}])
        self.assertEqual((d["added"], d["removed"]), (["two.py"], ["one.py"]))
        self.assertEqual(d["ambiguous"], [{"added": ["two.py"], "removed": ["one.py"]}])
        self.assertEqual(d["affected"], ["main.py"])
        self.assertNotIn("old.py", [n["module"] for n in result["graph"]["nodes"]])
        self.same_as_clean(result)

    def test_old_new_dependency_cycle_and_unresolved(self):
        self.put("a.py", "from b import f\ndef g(): f()")
        self.put("top.py", "from a import g\ng()")
        self.scan("read")
        b = self.put("b.py", "from a import g\ndef f(): g()")
        added = self.scan()
        self.assertEqual(added["delta"]["affected"], ["a.py", "top.py"])
        self.assertTrue(added["graph"]["cycles"])
        self.assertFalse(added["graph"]["unresolved"])
        self.same_as_clean(added)
        b.unlink()
        deleted = self.scan()
        self.assertEqual(deleted["delta"]["affected"], ["a.py", "top.py"])
        self.assertFalse(deleted["graph"]["cycles"])
        self.assertTrue(deleted["graph"]["unresolved"])
        self.same_as_clean(deleted)

    def test_inventory_and_read_report(self):
        self.put("a.md", "same")
        self.scan("read", False)
        (self.root / "a.md").rename(self.root / "b.md")
        result = self.scan("read", False)
        self.assertIsNone(result["delta"]["affected"])
        self.assertEqual(result["changes"], {"added": 1, "removed": 1, "modified": 0})
        text = reports.markdown(dict(status="ok", operation="read", diagnostics=[], data=result))
        self.assertIn("renamed", text.lower())
        self.assertIn("a.md", text)
        self.assertIn("b.md", text)

    def test_scope_and_parser_invalidation(self):
        self.put("keep.py", "pass")
        self.put("ignored.py", "pass")
        first = self.scan("read")
        self.put(".read-codebaseignore", "ignored.py\n")
        scoped = self.scan()
        self.assertEqual(scoped["run"]["reason"], "PROFILE_CHANGED")
        self.assertEqual(scoped["run"]["actual"], "full")
        self.assertIsNone(scoped["delta"])
        self.assertIsNone(scoped["changes"])
        self.assertEqual(len(first["manifest"]["files"]), 2)
        from structure import Structure
        init = Structure.__init__
        def changed(analyzer, *args, **kwargs):
            init(analyzer, *args, **kwargs)
            analyzer.versions["extractor"] = "future"
        with patch.object(Structure, "__init__", changed):
            result = self.scan()
        self.assertEqual(result["run"]["reason"], "PROFILE_CHANGED")
        self.assertEqual(result["run"]["metrics"]["parsed"], 1)
        self.assertIsNone(result["delta"])

    def test_cache_corruption_falls_back_without_repairing_history(self):
        self.put("app.py", "def run(): pass")
        first = self.scan("read")
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute("UPDATE syntax_cache SET body=?", (b'{}',))
        rebuilt = self.scan()
        self.assertEqual((rebuilt["run"]["actual"], rebuilt["run"]["reason"]), ("full", "CACHE_INVALID"))
        self.assertEqual(rebuilt["graph"], first["graph"])
        self.assertEqual(self.scan()["run"]["actual"], "reuse")
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute("UPDATE objects SET body=? WHERE digest=?", (b'{}', first["manifest"]["graph_hash"]))
        bad = baseline.create(self.root, self.output, requested="update", structural=True)
        self.assertEqual(bad["diagnostics"][0]["code"], "INDEX_CORRUPT")

    def test_skip_changes_are_not_deletions(self):
        p = self.put("large.py", "pass")
        self.put("sibling.py", "pass")
        self.scan("read")
        p.write_bytes(b" " * (1024 * 1024 + 1))
        result = self.scan()
        self.assertEqual(result["run"]["reason"], "PROFILE_CHANGED")
        self.assertIsNone(result["delta"])
        self.assertIsNone(result["changes"])
        self.assertNotIn("large.py", str(result["manifest"]["profile"]))

    def test_cache_rollback_and_missing_legacy_cache(self):
        path = self.put("a.py", "def foo(): pass")
        self.scan("read")
        path.write_bytes(b"def bar(): pass")
        with patch.object(store, "publish_pointer", side_effect=sqlite3.OperationalError()):
            bad = baseline.create(self.root, self.output, requested="update", structural=True)
        self.assertEqual(bad["status"], "error")
        self.put("a.py", "def foo(): pass")
        after = self.scan()
        self.assertEqual((after["run"]["actual"], after["manifest"]["parent"]), ("reuse", "S001"))
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute("DROP TABLE syntax_cache")
        fresh = self.scan()
        self.assertEqual(fresh["run"]["reason"], "CACHE_INVALID")
        self.assertEqual(fresh["graph"], after["graph"])

    def test_cache_lane_isolation_and_shadowed_calls(self):
        self.put(".git/HEAD", "ref: refs/heads/alpha\n")
        self.put("a.py", "def run(): pass\ndef test(run): run()\n")
        self.put("b.py", "from a import run\nrun()")
        first = self.scan("read")
        self.put(".git/HEAD", "ref: refs/heads/beta\n")
        self.put("b.py", "from a import test")
        other = self.scan("read")
        self.assertIsNone(other["manifest"]["parent"])
        self.put(".git/HEAD", "ref: refs/heads/alpha\n")
        result = self.scan()
        self.assertEqual(result["run"]["actual"], "incremental")
        self.assertEqual(result["manifest"]["parent"], "S001")
        self.assertEqual(result["run"]["metrics"]["reused"], 1)
        self.assertIn("shadowed_call", [u["reason"] for u in result["graph"]["unresolved"]])
        self.assertNotEqual(result["graph"], first["graph"])
        self.same_as_clean(result)

    def test_missing_symbol_becomes_ambiguous_without_direct_edge(self):
        self.put("main.py", "from lib import missing")
        self.put("lib.py", "def other(): pass")
        first = self.scan("read")
        self.assertEqual(first["graph"]["unresolved"][0]["reason"], "missing_symbol")
        self.put("lib.pyi", "def missing(): ...")
        result = self.scan()
        self.assertEqual(result["graph"]["unresolved"][0]["reason"], "ambiguous_module")
        self.assertIn("main.py", result["delta"]["affected"])
        self.same_as_clean(result)

    def test_long_reverse_cycle_and_disconnected_file(self):
        paths = [f"m{i}.py" for i in range(3000)]
        graph = dict(nodes=[dict(id=p, module=p) for p in paths + ["isolated.py"]],
                     edges=[dict(source=p, target=paths[i - 1], kind="imports", evidence=[])
                            for i, p in enumerate(paths)])
        self.assertEqual(changes.affected(graph, graph, {paths[0]}), sorted(paths[1:]))

    @unittest.skipUnless(TS, "needs TypeScript parser")
    def test_alias_global_change_and_barrel(self):
        self.put("core.ts", "export function f() {}")
        self.put("index.ts", "export { f } from './core'")
        self.put("app.tsx", "import { f } from '@lib'; f()")
        self.put("tsconfig.json", '{"compilerOptions":{"paths":{"@lib":["./index"]}}}')
        self.scan("read")
        self.put("core.ts", "export function f() { return 1 }")
        result = self.scan()
        self.assertEqual(result["delta"]["affected"], ["app.tsx", "index.ts"])
        self.assertEqual(result["run"]["metrics"]["parsed"], 1)
        self.same_as_clean(result)
        self.put("tsconfig.json", '{"compilerOptions":{"paths":{"@lib":["./missing"]}}}')
        changed = self.scan()
        self.assertEqual((changed["run"]["actual"], changed["run"]["reason"]), ("full", "GLOBAL_CHANGE"))
        self.assertEqual(changed["run"]["metrics"]["parsed"], 3)
        self.assertIsNone(changed["delta"])
        self.same_as_clean(changed)


if __name__ == "__main__":
    unittest.main()
