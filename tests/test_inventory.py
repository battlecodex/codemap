"""Synthetic scanner tests. All fixture writes occur in a private test directory."""
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills/read-codebase"
sys.path.insert(0, str(SKILL / "scripts"))
import inventory as inv


class InventoryTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory(prefix="inventory test ", dir=ROOT)
        self.addCleanup(scratch.cleanup)
        self.base = Path(scratch.name)
        self.target = self.base / "contoh Ω"
        self.target.mkdir()

    def put(self, path, text="pass"):
        dest = self.target / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(text if isinstance(text, bytes) else text.encode("utf8"))
        return dest

    def scan(self, status="ok"):
        result = inv.scan(self.target)
        self.assertEqual(result["status"], status, result)
        data = result["data"]
        coverage = data["coverage"]
        self.assertEqual(coverage["found"], coverage["eligible"] + sum(coverage["skipped"].values()))
        self.assertEqual(coverage["eligible"], coverage["parsed"] + coverage["failed"])
        self.assertEqual(len(data["files"]), coverage["parsed"])
        self.assertEqual(data["complete"], status == "ok")
        return data

    @staticmethod
    def paths(data):
        return [entry["path"] for entry in data["files"]]

    def test_stack_and_stability(self):
        self.put("ui baru/Écran.TSX", "export const T = () => <p>hai</p>")
        self.put("ui baru/package.json", '{"dependencies":{"next":"1","react":"2","private-name":"HIDDEN"}}')
        self.put("api/requirements.txt", "# flask\nFastAPI[standard]>=0.100\n")
        self.put("api/pyproject.toml", '[project]\ndependencies=["SQLAlchemy>=2"]')
        self.put("api/main.py", "raise Exception('HIDDEN')")
        self.put("mock.json", '{"dependencies":{"vue":"1"}}')
        data = self.scan()
        self.assertEqual(data, self.scan())
        self.assertEqual(self.paths(data), sorted(self.paths(data)))
        self.assertIn("ui baru/Écran.TSX", self.paths(data))
        self.assertEqual(data["languages"]["TSX"], 1)
        self.assertEqual({x["name"] for x in data["stack"]}, {"Next.js", "React", "FastAPI", "SQLAlchemy"})
        self.assertNotIn("HIDDEN", json.dumps(data))
        self.assertNotIn("private-name", json.dumps(data))

    def test_never_open_sensitive_ignored_or_oversized_files(self):
        self.put(".gitignore", "ignore-me.py\n!.env\n!secrets.py\n!node_modules/\n")
        for path in [".env", ".env.test", ".npmrc", ".aws/config", "id_rsa", "config.p12",
                     "credentials.json", "secrets.py", "api_token.txt", "private-key.pem",
                     "db.sqlite3", "local.db-wal", "dump.sql", "schema.sql.gz", "ignore-me.py",
                     "node_modules/x.py", "UPLOADS/photo.py", "backups/x.py", "_backup_demo/x.ts",
                     "dist/test.js", "vendor/x.js", ".next/cache/x.ts", "logs/build.log",
                     ".git/config", ".venv/bin/file.py", "object.png"]:
            self.put(path, "SYNTHETIC_MARKER")
        self.put("oversized.py", b"a" * (inv.MAX_BYTES + 1))
        self.put("ok.py")
        with patch.object(inv, "read_bytes", wraps=inv.read_bytes) as reads:
            data = self.scan()
        self.assertEqual(self.paths(data), ["ok.py"])
        self.assertEqual([c.args[0].name for c in reads.call_args_list], [".gitignore", "ok.py"])
        self.assertEqual(data["coverage"]["skipped"]["oversize"], 1)
        self.assertGreater(data["pruned"]["generated"], 0)
        for forbidden in ("SYNTHETIC_MARKER", "api_token", "credentials.json", "ignore-me"):
            self.assertNotIn(forbidden, json.dumps(data))

    def test_ignore_rules_without_git(self):
        self.put(".gitignore", "# comment\n/root.py\n**/tmp/*.ts\n*.gen.py\nblocked/\n!blocked/keep.py\n"
                 "web/**/test?.[jt]s\nliteral\\*.txt\n\\#skip.py\n")
        self.put("web/.gitignore", "!keep.gen.py\n/near.py\n")
        self.put("web/.read-codebaseignore", "local.py\n")
        self.put(".read-codebaseignore", "custom/\n")
        for f in ["root.py", "web/root.py", "tmp/a.ts", "web/tmp/x.ts", "web/test1.js",
                  "web/a/b/test2.ts", "web/test10.js", "web/keep.gen.py", "other.gen.py",
                  "blocked/keep.py", "web/near.py", "web/sub/near.py", "web/local.py",
                  "custom/hidden.py", "#skip.py", "literal1.txt"]:
            self.put(f)
        self.assertEqual(self.paths(self.scan()), ["literal1.txt", "web/keep.gen.py", "web/root.py",
                                                  "web/sub/near.py", "web/test10.js"])

    def test_size_binary_and_invalid_manifest(self):
        self.put("ok.ts", b"x" * inv.MAX_BYTES)
        self.put("null.py", b"x" * 9000 + b"\0")
        self.put("not-utf.py", b"\xff\xfe")
        self.put("package.json", "{broken")
        data = self.scan("partial")
        self.assertEqual(self.paths(data), ["ok.ts", "package.json"])
        self.assertEqual(data["coverage"]["skipped"], {"binary": 1, "encoding": 1})
        self.assertEqual(data["issues"], {"invalid_manifest": 1})

    def test_denied_file_does_not_disappear(self):
        self.put("a.py")
        self.put("b.py")
        original = inv.read_bytes

        def deny(path, *args):
            if path.name == "b.py":
                raise PermissionError("NO_LEAK")
            return original(path, *args)

        with patch.object(inv, "read_bytes", side_effect=deny):
            data = self.scan("partial")
        self.assertEqual(self.paths(data), ["a.py"])
        self.assertEqual(data["coverage"]["failed"], 1)
        self.assertNotIn("NO_LEAK", json.dumps(data))

    def test_blocked_ignore_prunes_subtree(self):
        self.put("ok.py")
        self.put("bad/.gitignore", b"\xff")
        self.put("bad/dont-open.py")
        with patch.object(inv, "read_bytes", wraps=inv.read_bytes) as reads:
            data = self.scan("partial")
        self.assertEqual(self.paths(data), ["ok.py"])
        self.assertNotIn("dont-open.py", [c.args[0].name for c in reads.call_args_list])
        self.put(".read-codebaseignore", "x" * (inv.MAX_IGNORE_BYTES + 1))
        self.assertEqual(inv.scan(self.target)["status"], "error")

    def test_directory_denied(self):
        self.put("ok.py")
        self.put("hidden/a.ts")
        original = os.scandir

        def deny(path):
            if Path(path).name == "hidden":
                raise PermissionError
            return original(path)

        with patch.object(inv.os, "scandir", side_effect=deny):
            self.assertEqual(self.paths(self.scan("partial")), ["ok.py"])
        with patch.object(inv.os, "scandir", side_effect=PermissionError):
            self.assertEqual(inv.scan(self.target)["status"], "error")

    def test_normalization_and_unsafe_names(self):
        self.assertEqual(inv.name_key("É.ts"), inv.name_key("e\u0301.TS"))
        self.assertEqual(inv.name_key("File.PY"), inv.name_key("file.py"))
        self.put("É.ts")
        self.put("e\u0301.TS")
        if len(list(self.target.iterdir())) != 2:
            self.skipTest("Filesystem normalizes Unicode aliases")
        data = self.scan("partial")
        self.assertEqual(data["issues"]["collision"], 2)
        self.assertEqual(data["files"], [])

    def test_link_escape_and_loop(self):
        outside = self.base / "outside"
        outside.mkdir()
        (outside / "external.py").write_text("pass")
        self.put("ok.py")
        for name, dest in (("escape", outside), ("loop", self.target)):
            link = self.target / name
            if os.name == "nt":
                subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
                                "New-Item -ItemType Junction -Path $env:TEST_LINK -Target $env:TEST_TARGET | Out-Null"],
                               env=dict(os.environ, TEST_LINK=str(link), TEST_TARGET=str(dest)),
                               check=True, timeout=15)
                self.assertTrue(link.is_junction())
            else:
                link.symlink_to(dest, target_is_directory=True)
        self.assertEqual(self.paths(self.scan()), ["ok.py"])
        self.assertEqual(self.scan()["pruned"]["link"], 2)

    def test_file_symlink(self):
        target = self.base / "external.py"
        target.write_text("pass")
        try:
            (self.target / "linked.py").symlink_to(target)
        except OSError as exc:
            if getattr(exc, "winerror", None) == 1314:
                self.skipTest("Windows symlink privilege not available")
            raise
        self.assertEqual(self.scan()["pruned"]["link"], 1)

    def test_symlink_metadata_and_auth_source(self):
        import stat
        self.put("auth.py")
        self.put("auth.json", "HIDDEN")
        self.put("login.ts")
        original = Path.lstat

        def simulated(path):
            if path.name == "login.ts":
                return os.stat_result((stat.S_IFLNK,) + (0,) * 9)
            return original(path)

        with patch.object(Path, "lstat", simulated):
            data = self.scan()
        self.assertEqual(self.paths(data), ["auth.py"])
        self.assertEqual(data["pruned"]["link"], 1)

    def test_unreadable_only_input_is_error(self):
        self.put("a.py")
        with patch.object(inv, "read_bytes", side_effect=PermissionError):
            self.assertEqual(inv.scan(self.target)["status"], "error")

    def test_replaced_input_is_not_read(self):
        path = self.put("a.py")
        info = path.lstat()
        path.rename(self.base / "previous")
        self.put("a.py", "HIDDEN")
        with patch.object(inv.os, "open", side_effect=AssertionError("unexpected open")):
            with self.assertRaises(OSError):
                inv.read_bytes(path, info, self.target, inv.MAX_BYTES)

    def test_read_only_audit(self):
        self.put("web/App.tsx")
        self.put("service/main.py")
        self.put(".gitignore", "skipped.py")
        self.put("skipped.py")
        self.put(".env", "HIDDEN")
        # Isolate the irreversible audit hook in a short-lived process.
        program = """
import os, sys
sys.path.insert(0, sys.argv[1])
import inventory
def audit(event, args):
    if event == "open":
        path, _, flags = args
        if flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND):
            raise AssertionError("write attempt")
        if isinstance(path, str) and os.path.basename(path) in {".env", "skipped.py"}:
            raise AssertionError("private input opened")
    if event in {"os.mkdir","os.remove","os.rmdir","os.rename","os.chmod","os.link","os.symlink",
                 "os.system","subprocess.Popen","socket.connect"}:
        raise AssertionError(event)
sys.addaudithook(audit)
assert inventory.scan(sys.argv[2])["status"] == "ok"
"""
        subprocess.run([sys.executable, "-I", "-B", "-c", program, str(SKILL / "scripts"),
                        str(self.target)], check=True, timeout=15)

    def test_hardlink_excluded(self):
        secret = self.put(".env", "HIDDEN")
        (self.target / "safe.py").hardlink_to(secret)
        with patch.object(inv, "read_bytes", wraps=inv.read_bytes) as reads:
            self.assertEqual(self.scan()["files"], [])
            reads.assert_not_called()

    def test_isolated_cli(self):
        skill = shutil.copytree(SKILL, self.base / "copy")
        self.put("inventory.py", "raise RuntimeError('wrong module')")
        self.put("sample.ts", "const v = 1")
        self.put(".env", "NO_LEAK")
        cmd = [sys.executable, "-I", "-B", str(skill / "scripts/read_codebase.py"),
               "--root", str(self.target)]

        def state():
            return {f.name: sha256(f.read_bytes()).digest() for f in self.target.iterdir()}

        def run(*args, expected=0):
            proc = subprocess.run(cmd + list(args), cwd=self.target, capture_output=True, timeout=15)
            self.assertEqual(proc.returncode, expected, proc)
            self.assertFalse(proc.stderr)
            self.assertNotIn(b"NO_LEAK", proc.stdout)
            return json.loads(proc.stdout)

        before = state()
        result = run("--inventory")
        self.assertEqual(result["operation"], "inventory")
        self.assertEqual(self.paths(result["data"]), ["inventory.py", "sample.ts"])
        run("--inventory", "--check", expected=1)
        run("--inventory", "--request", "/read", expected=1)
        run("--inventory", "--output", str(self.base), expected=1)
        self.assertEqual(state(), before)
        self.put("package.json", "{")
        self.assertEqual(run("--inventory", expected=2)["status"], "partial")
        self.put(".gitignore", b"\xff")
        self.assertEqual(run("--inventory", expected=1)["status"], "error")
        self.assertEqual(run("--check", "--request", "/read", "--output", str(self.base))["operation"],
                         "preflight")
        self.assertFalse(list(skill.rglob("__pycache__")))


if __name__ == "__main__":
    unittest.main()
