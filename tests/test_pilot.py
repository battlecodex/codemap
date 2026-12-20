"""Exercise the private pilot on disposable synthetic data only."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
PILOT = ROOT / "docs/verification/P7.5/pilot.py"


class PilotTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory(dir=ROOT)
        self.addCleanup(folder.cleanup)
        base = Path(folder.name)
        self.root, self.output = base / "sample", base / "output"
        self.root.mkdir()
        (self.root / "hidden.py").write_text("def synthetic_symbol(): return 10\n")
        (self.root / ".env").write_text("PILOT_SENTINEL")

    def call(self, output, expected):
        p = subprocess.run([sys.executable, "-I", "-B", str(PILOT), "--root", str(self.root),
                            "--output", str(output)], capture_output=True, timeout=90)
        self.assertEqual(p.returncode, expected, p.stderr[:200])
        self.assertFalse(p.stderr)
        for marker in (b"synthetic_symbol", b"hidden.py", b"PILOT_SENTINEL", self.root.name.encode()):
            self.assertNotIn(marker, p.stdout)
        return json.loads(p.stdout)

    def test_protect_target_and_existing_output(self):
        self.call(self.root / "data", 1)
        self.assertFalse((self.root / "data").exists())
        self.output.mkdir()
        self.call(self.output, 1)
        self.assertEqual(list(self.output.iterdir()), [])

    def test_guard_blocks_even_attempted_writes_and_network(self):
        self.output.mkdir()
        code = """
import runpy, socket, sys
from pathlib import Path
pilot = runpy.run_path(sys.argv[1])
root, output = map(Path, sys.argv[2:])
blocked = []
pilot["guard"](root, output, blocked)
(output / "allowed").write_bytes(b"ok")
for probe in (lambda: (root / "file").write_bytes(b"no"), socket.socket,
              lambda: sys.audit("sqlite3.connect", (root / "db").as_uri() + "?mode=rwc")):
    try:
        probe()
    except PermissionError:
        continue
    raise AssertionError("guard inactive")
assert blocked == ["OUTSIDE_OUTPUT", "NETWORK_OR_EXECUTION", "OUTSIDE_OUTPUT"]
"""
        subprocess.run([sys.executable, "-I", "-B", "-c", code, str(PILOT), str(self.root),
                        str(self.output)], check=True, timeout=15)
        self.assertFalse((self.root / "file").exists())
        self.assertEqual((self.output / "allowed").read_bytes(), b"ok")

    def test_records_stable_replay(self):
        result = self.call(self.output, 0)
        self.assertTrue(result["unchanged"])
        self.assertTrue(result["same_graph"])
        self.assertEqual(result["reparsed"], 0)
        self.assertEqual(result["blocked"], 0)
        for name in ("index.sqlite", "graph.json", "graph.html", "INDEX.md"):
            self.assertTrue(list(self.output.rglob(name)), name)
        self.assertFalse(any(b"PILOT_SENTINEL" in f.read_bytes()
                             for f in self.output.rglob("*") if f.is_file()))

    def test_syntax_error_stays_private(self):
        (self.root / "hidden.py").write_text("def broken(:")
        data = self.call(self.output, 1)
        self.assertEqual(data["problem"], "PARSE_ERROR")
        self.assertTrue(data["unchanged"])
        self.assertFalse(list(self.output.rglob("graph.html")))
