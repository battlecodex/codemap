"""Offline viewer export against an isolated installed copy."""
import base64
from hashlib import sha256
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import unittest

from test_structural import StructuralFixture, ROOT
from test_operations import state


class ViewerTests(StructuralFixture):
    def export(self, suffix="", error=None):
        result = self.invoke("--request", "/read-codebase architecture" + suffix, "--save-viewer",
                             no_site=True, expected=1 if error else 0)
        if error:
            self.assertEqual(result["diagnostics"][0]["code"], error)
            self.assertIsNone(result["data"])
            return
        d = result["data"]
        self.assertEqual(d["viewer"], "reports/" + d["snapshot"] + "/graph.html")
        return self.output / d["project"] / d["viewer"]

    def payload(self, path):
        html = path.read_text(encoding="utf8")
        self.assertIn("default-src 'none'", html)
        js, = re.findall(r"<script>(.*?)</script>", html, re.S)
        self.assertIn("sha256-" + base64.b64encode(sha256(js.encode()).digest()).decode(), html)
        raw, = re.findall(r'<script type="application/json" id="snapshot">(.*?)</script>', html, re.S)
        self.assertNotIn("<", raw)
        return json.loads(raw)

    def test_historical_full_graph_and_existing_reports(self):
        for i in range(34):
            self.put(f"web/f{i}.py", f"def fn{i}(): pass\n")
        original = self.read("--save-reports")["data"]
        self.put("web/f33.py", "def changed(): pass\n")
        self.invoke("--request", "/update")
        before = state(self.output)
        self.put("web/f1.py", "PRIVATE_SENTINEL(")
        target = state(self.target)
        path = self.export(" --at S001")
        doc = self.payload(path)
        self.assertEqual(doc["snapshot"], "S001")
        self.assertEqual(doc["graph"], original["graph"])
        self.assertEqual(doc["graph_hash"], original["manifest"]["graph_hash"])
        self.assertNotIn(str(self.target), path.read_text(encoding="utf8"))
        self.assertEqual(state(self.target), target)
        self.export(" --at S001", "EXPORT_EXISTS")
        files = state(self.output)
        files.pop(path.relative_to(self.output))
        self.assertEqual(files, before)
        self.assertEqual(self.payload(self.export())["snapshot"], "S002")

    def test_explicit_only_and_empty(self):
        self.export(error="NO_BASELINE")
        self.assertFalse(self.output.exists())
        self.invoke("--request", "/read")
        self.export(error="GRAPH_UNAVAILABLE")
        self.read()
        self.export(" --at S900", "SNAPSHOT_NOT_FOUND")
        self.invoke("--request", "/read-codebase architecture")
        self.assertFalse(list(self.output.rglob("graph.html")))
        self.assertEqual(self.payload(self.export())["graph"]["nodes"], [])

    def test_reject_invalid_combinations(self):
        for action, extra in [("read", []), ("graph export", []), ("architecture", ["--check"]),
                              ("architecture", ["--save-viewer"]), ("architecture", ["--save-graph"])]:
            result = self.invoke("--request", "/read-codebase " + action, "--save-viewer", *extra, expected=1)
            self.assertEqual(result["diagnostics"][0]["code"], "INVALID_ARGUMENT")
        self.assertFalse(self.output.exists())

    def test_preserve_existing_destination(self):
        data = self.read()["data"]
        path = self.output / data["manifest"]["project"] / "reports/S001/graph.html"
        path.parent.mkdir(parents=True)
        path.write_bytes(b"existing data")
        self.export(error="EXPORT_EXISTS")
        self.assertEqual(path.read_bytes(), b"existing data")

    def test_hostile_data_is_never_script(self):
        import sys
        sys.path.insert(0, str(ROOT / "skills/read-codebase/scripts"))
        try:
            import viewer
        finally:
            sys.path.pop(0)
        bad = "</script><img src=x onerror=alert(1)>\u2028&"
        doc = dict(project="test", lane=bad, snapshot="S001", graph={}, graph_hash="hash", profile={})
        with TemporaryDirectory(dir=ROOT) as tmp:
            page = Path(tmp) / "viewer.html"
            page.write_bytes(viewer.document(doc))
            self.assertEqual(self.payload(page)["lane"], bad)
            self.assertNotIn(b"<img", page.read_bytes())


if __name__ == "__main__":
    unittest.main()
