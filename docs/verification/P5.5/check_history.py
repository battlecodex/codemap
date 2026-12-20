"""Verify layer relations during H01-H12, alongside the original P3.5 gate."""
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "skills/read-codebase/scripts")]
from layers_fixture import application
from test_resilience import ResilienceTests
from structure import Structure
from equivalence import state
import graph_query


class LayerHistory(ResilienceTests):
    def view(self, version=None):
        before = state(self.root), state(self.out)
        response = graph_query.execute(self.root, self.out, version, {}, False, action="layers")
        self.assertEqual(response["status"], "ok", response["diagnostics"])
        self.assertEqual(before, (state(self.root), state(self.out)))
        return response["data"]

    def scan(self, *args, **kwargs):
        result = super().scan(*args, **kwargs)
        saved = result["data"]["manifest"]
        current = self.view()
        self.assertEqual((current["snapshot"], current["graph_hash"], current["lane"]),
                         (saved["snapshot"], saved["graph_hash"], saved["lane"]))
        if any(f["path"] == "service/routes.py" for f in saved["files"]):
            row, = current["contracts"]
            self.assertEqual((row["method"], row["path"]), ("GET", "/tickets"))
            facts = current["layers"]["backend"]["facts"]
            checks = current["layers"]["backend"]["endpoints"][0]["checks"]
            roles = [facts[j] for j in checks if facts[j]["kind"] == "role"]
            self.assertEqual({f["role"] for f in roles}, {"member", "admin"})
            moved = any(f["path"] == "service/policy.py" for f in saved["files"])
            proofs = {p["id"]: p["path"] for p in current["evidence"]}
            self.assertEqual({proofs[f["site"]] for f in roles},
                             {"service/policy.py" if moved else "service/routes.py"})
        return result

    def start_app(self):
        for file, text in application().items():
            p = self.root / file
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(text.encode())
        self.scan("read")
        self.assertTrue(self.sequence())

    def sequence(self, version=None):
        return self.view(version)["diagrams"]["sequence"]["mermaid"]

    def test_h01_h04(self):
        for stage, action in (("A", "read"), ("B", "update"), ("C", "read"), ("C", "update")):
            self.tickets(stage)
            saved = self.scan(action)["data"]
            report = self.view()
            self.assertEqual(len(report["layers"]["events"]["candidates"]), int(stage == "C"))
            self.assertEqual(len(report["contracts"][0]["events"]), int(stage == "C"))
            self.assertFalse(report["diagrams"]["sequence"]["mermaid"])
        self.assertEqual(saved["run"]["actual"], "reuse")
        self.assertEqual(self.view("S003")["layers"], self.view("S004")["layers"])
        self.assertFalse(self.view("S002")["layers"]["events"]["facts"])

    def test_h05(self):
        self.start_app()
        path = self.root / "desk/auth.py"
        old = path.stat()
        path.write_bytes(path.read_bytes().replace(b"403", b"401"))
        os.utime(path, ns=(old.st_atime_ns, old.st_mtime_ns))
        self.assertEqual((old.st_size, old.st_mtime_ns), (path.stat().st_size, path.stat().st_mtime_ns))
        self.scan()
        self.assertIn("401", self.sequence())
        self.assertIn("403", self.sequence("S001"))

    def test_h06(self):
        self.start_app()
        path = (self.root / "desk/storage.py").rename(self.root / "desk/repo.py")
        route = self.root / "desk/api.py"
        route.write_bytes(route.read_bytes().replace(b".storage", b".repo"))
        self.scan()
        self.assertTrue(self.sequence())
        original = path.read_bytes()
        path.unlink()
        self.scan()
        self.assertFalse(self.sequence())
        self.assertTrue(self.sequence("S002"))
        path.write_bytes(original)
        self.scan()
        self.assertTrue(self.sequence())

    def test_h07(self):
        self.start_app()
        profile = Structure.profile

        def upgrade(*args):
            result = profile(*args)
            result["parser"]["fixture"] = "next"
            return result

        with patch.object(Structure, "profile", upgrade):
            updated = self.scan()["data"]
        self.assertEqual(updated["run"]["reason"], "PROFILE_CHANGED")
        self.assertEqual(self.view("S001")["layers"], self.view()["layers"])

    def test_h10(self):
        self.start_app()
        ignore = self.root / ".read-codebaseignore"
        ignore.write_bytes(b"desk/models.py\n")
        self.assertIsNone(self.scan()["data"]["delta"])
        self.assertFalse(self.sequence())
        self.assertFalse(self.view()["diagrams"]["erd"]["mermaid"])
        ignore.unlink()
        self.scan()
        self.assertTrue(self.sequence())

    def test_h11(self):
        self.start_app()
        route = self.root / "desk/api.py"
        before = route.read_bytes()
        route.write_bytes(before.replace(b"    change(db, cache)", b"    pass"))
        self.scan()
        route.write_bytes(before)
        self.scan()
        self.assertEqual(self.sequence(), self.sequence("S001"))
        self.assertFalse(self.sequence("S002"))

    def test_h12(self):
        self.start_app()
        api = self.root / "desk/api.py"
        api.write_bytes(api.read_bytes().replace(b".storage", b".bridge"))
        self.scan()
        self.assertFalse(self.sequence())
        (self.root / "desk/bridge.py").write_bytes(
            b"from .storage import change as save\nfrom .api import create\n"
            b"def change(db, cache):\n    create(db, cache)\n    save(db, cache)\n")
        self.scan()
        self.assertTrue(self.sequence())
        self.assertFalse(self.view()["truncated"])
        self.assertEqual(len(self.view()["contracts"][0]["calls"]), 2)


if __name__ == "__main__":
    cases = [name for name in unittest.defaultTestLoader.getTestCaseNames(LayerHistory)
             if name.startswith("test_h") and (name in LayerHistory.__dict__ or name.startswith(("test_h08", "test_h09")))]
    result = unittest.TextTestRunner(verbosity=2).run(unittest.TestSuite(LayerHistory(n) for n in cases))
    if not result.wasSuccessful() or result.skipped or result.testsRun != 9:
        raise SystemExit("Incomplete layer history gate")
    print("PASS H01-H12 layer queries")
