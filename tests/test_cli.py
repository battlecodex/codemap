"""Black-box checks against a copy of the installable skill, never a real project."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills/read-codebase"


class Foundation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory(prefix="skill test ü ", dir=ROOT)
        cls.addClassCleanup(temp.cleanup)
        cls.base = Path(temp.name)
        cls.target = cls.base / "project Ω"
        cls.target.mkdir()
        (cls.target / "source.py").write_bytes(b"raise RuntimeError('do not run')")
        (cls.target / "json.py").write_bytes(b"raise ImportError('untrusted module')")
        cls.output = cls.base / "project Ω sibling" / "new folder"
        cls.cli = shutil.copytree(SKILL, cls.base / "installed skill") / "scripts/read_codebase.py"
        assert cls.cli.is_file(), "Missing CLI in skill package"

    def setUp(self):
        self.env = os.environ.copy()
        self.env.pop("READ_CODEBASE_HOME", None)
        # Exercise the default policy without depending on the real user profile.
        for key in ("LOCALAPPDATA", "HOME", "XDG_DATA_HOME", "USERPROFILE"):
            self.env[key] = str(self.base)

    def tearDown(self):
        self.assertFalse(self.output.parent.exists())
        self.assertEqual({p.name: p.read_bytes() for p in self.target.iterdir()}, {
            "source.py": b"raise RuntimeError('do not run')",
            "json.py": b"raise ImportError('untrusted module')",
        })

    def call(self, request, *extra, code=None, check=True, root=True, stdin=None):
        command = [sys.executable, "-I", "-B", str(self.cli)]
        if root:
            command += ["--root", str(self.target)]
        if check:
            command.append("--check")
        if request is not None:
            command += ["--request", request]
        result = subprocess.run(command + list(map(str, extra)), env=self.env, cwd=self.target,
                                input=stdin, capture_output=True, timeout=15)
        self.assertEqual(result.stderr, b"")
        payload = json.loads(result.stdout)
        self.assertEqual(payload["schema"], 1)
        self.assertEqual(result.returncode, 1 if code else 0, payload)
        if code:
            self.assertEqual(payload["status"], "error")
            self.assertEqual(payload["diagnostics"][0]["code"], code)
            self.assertIsNone(payload["data"])
        else:
            self.assertEqual(payload["status"], "ok")
            self.assertEqual(payload["diagnostics"], [])
            self.assertEqual(payload["operation"], "preflight")
            self.assertFalse(payload["data"]["executed"])
        return payload

    def test_explicit_triggers(self):
        for req, action in [("/read", "read"), ("/update", "update"),
                            ("$read-codebase", "read"), ("/read-codebase", "read"),
                            ("$read-codebase update", "update")]:
            with self.subTest(req=req):
                data = self.call(req, "--output", self.output)["data"]
                self.assertEqual(data["action"], action)
                self.assertEqual(data["output_source"], "argument")

    def test_unrelated_input(self):
        for req in ["", "/readme", "/update-deps", "/read-codebaseX", "$read-codebase2",
                    "please /read", "/read README.md", "/update packages",
                    "git pull", "/READ", "/read-codebase; echo bad"]:
            with self.subTest(req=req):
                self.call(req, code="INVALID_ARGUMENT")

    def test_actions(self):
        for op in "read update quick deep history status graph architecture frontend backend database events layers verify".split():
            with self.subTest(op=op):
                data = self.call("/read-codebase " + op)["data"]
                self.assertEqual(data["action"], op)
                self.assertEqual(data["output_source"], "default")
        for expr, ids in [('flow "Daftar tiket" --at S002', ["S002"]),
                          ('impact "Board"', []), ('ask "Why?"', []),
                          ("graph --at S1000", ["S1000"]), ("show S010", ["S010"]),
                          ("diff S002 S001", ["S002", "S001"]), ("diff S010 S010", ["S010", "S010"])]:
            with self.subTest(expr=expr):
                data = self.call("$read-codebase " + expr)["data"]
                self.assertEqual(data["action"], expr.split()[0])
                self.assertEqual(data["snapshots"], ids)

    def test_bad_grammar(self):
        for expr in ["read now", "unknown", "show", "show S000", "show S0001", "show S12",
                     "show S00１", "show S001 --at S002", "diff S001", "diff S001 S002 S003",
                     'ask ""', 'ask "  "', "ask plain", 'ask "a" "b"', 'ask "a"--at S003',
                     'flow "x', 'impact "bad\\q"', "quick --at S001", "graph --at S001 --at S002"]:
            with self.subTest(expr=expr):
                self.call("/read-codebase " + expr, code="INVALID_ARGUMENT")

    def test_text_is_data(self):
        question = 'cek "Ω" --root X & echo injected > secret.txt'
        message = '/read-codebase ask ' + json.dumps(question, ensure_ascii=False) + ' --at S100'
        reply = self.call("-", stdin=message.encode("utf-8"))
        self.assertEqual(reply["data"]["snapshots"], ["S100"])
        self.assertNotIn("injected", str(reply))
        self.call("-", stdin=b"\xff", code="INVALID_ARGUMENT")
        self.call("-", stdin=b"/read" + b" " * 65536, code="INVALID_ARGUMENT")

    def test_alias_limits(self):
        for req in ["/read quick", "/update --at S001", "/update --root X"]:
            self.call(req, code="INVALID_ARGUMENT")

    def test_no_claim_of_execution(self):
        self.call("/read-codebase frontend", "--output", self.output, check=False, code="NO_BASELINE")
        self.call("/read-codebase backend", "--output", self.output, check=False, code="NO_BASELINE")
        self.call("/read-codebase database", "--output", self.output, check=False, code="NO_BASELINE")
        self.call("/read-codebase events", "--output", self.output, check=False, code="NO_BASELINE")
        self.call("/read-codebase layers", "--output", self.output, check=False, code="NO_BASELINE")
        self.call('/read-codebase flow "ticket"', "--output", self.output, check=False, code="NO_BASELINE")
        self.call('/read-codebase impact "ticket"', "--output", self.output, check=False, code="NO_BASELINE")
        for req in ['/read-codebase ask "ticket"', "/read-codebase verify"]:
            reply = self.call(req, "--output", self.output, check=False, code="NO_BASELINE")
            self.assertIn(reply["operation"], ("ask", "verify"))

    def test_cli_errors(self):
        self.call(None, code="INVALID_ARGUMENT")
        self.call("/read", "--bogus", code="INVALID_ARGUMENT")
        self.call("/read", "--check", code="INVALID_ARGUMENT")
        self.call("/read", "--out", self.output, code="INVALID_ARGUMENT")
        self.call("/read", "--request", "/update", code="INVALID_ARGUMENT")
        self.call("/read", "--output", self.output, "--output", self.output, code="INVALID_ARGUMENT")
        self.call("/read", root=False, code="ROOT_REQUIRED")
        self.call("/read", "--root", self.base, code="AMBIGUOUS_ROOT")
        for bad in (self.base / "missing", self.target / "source.py"):
            self.call("/read", "--root", bad, root=False, code="INVALID_ROOT")

    def test_output_boundary(self):
        for path in [self.target, self.target / "new/sub", ".", "sub", self.base / "missing/.." / self.target.name]:
            with self.subTest(path=path):
                self.call("/read", "--output", path, code="UNSAFE_OUTPUT")
        file = self.base / "file"
        file.touch()
        for path in [file, file / "sub", ""]:
            self.call("/read", "--output", path, code="INVALID_OUTPUT")
        if os.name == "nt":
            self.call("/read", "--output", str(self.target).upper(), code="UNSAFE_OUTPUT")

    def test_configuration_precedence(self):
        self.env["READ_CODEBASE_HOME"] = str(self.output)
        self.assertEqual(self.call("/read")["data"]["output_source"], "environment")
        self.env["READ_CODEBASE_HOME"] = str(self.target)
        self.call("/read", code="UNSAFE_OUTPUT")
        self.call("/read", "--output", self.output)
        self.env.pop("READ_CODEBASE_HOME")
        for key in ("LOCALAPPDATA", "HOME", "XDG_DATA_HOME", "USERPROFILE"):
            self.env[key] = str(self.target)
        self.call("/read", code="UNSAFE_OUTPUT")

    def test_output_link_points_back_into_target(self):
        link = self.base / "alias"
        if os.name == "nt":
            # Both arguments refer only to paths generated by this test.
            subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
                            "New-Item -ItemType Junction -Path $env:TEST_LINK -Target $env:TEST_TARGET | Out-Null"],
                           env=dict(self.env, TEST_LINK=str(link), TEST_TARGET=str(self.target)),
                           check=True, timeout=15)
            self.assertTrue(link.is_junction())
        else:
            link.symlink_to(self.target, target_is_directory=True)
        self.call("/read", "--output", link / "future", code="UNSAFE_OUTPUT")
        self.call("/read", "--output", self.base / "missing/../alias/future", code="UNSAFE_OUTPUT")
        self.call("/read", "--root", link, "--output", self.target / "future",
                  root=False, code="UNSAFE_OUTPUT")


if __name__ == "__main__":
    unittest.main()
