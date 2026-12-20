"""P8.1 distributable skills. Never write host configuration or call a host."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "adapters"))
import build_packages as build

# Independent expectations for the six user-scope layouts.
PATHS = {
    "claude-code": ".claude/skills",
    "codex": ".agents/skills",
    "antigravity": ".gemini/config/skills",
    "kiro": ".kiro/skills",
    "opencode": ".config/opencode/skills",
    "hermes": ".hermes/skills",
}


class PackageTests(unittest.TestCase):
    def test_six_archives_reproducible(self):
        self.assertEqual(set(build.HOSTS), set(PATHS))
        with TemporaryDirectory(dir=ROOT) as temp:
            output = Path(temp) / "out"
            build.write_packages(output)
            manifest = json.loads((output / "manifest.json").read_bytes())
            for host, parent in PATHS.items():
                entry = manifest["packages"][host]
                blob = (output / entry["archive"]).read_bytes()
                self.assertEqual(sha256(blob).hexdigest(), entry["sha256"])
                self.assertEqual(blob, build.archive(host))
                prefix = parent + "/read-codebase/"
                self.assertEqual(entry["skill"], prefix.rstrip("/"))
                with ZipFile(BytesIO(blob)) as z:
                    files = z.namelist()
                    self.assertEqual(len(files), len(set(files)))
                    self.assertEqual(set(files) - {p for p in files if p.startswith(prefix)},
                                     {".config/opencode/commands/read-codebase.md"} if host == "opencode" else set())
                    self.assertEqual(prefix + "agents/openai.yaml" in files, host == "codex")
                    for doc in ("LICENSE", "THIRD_PARTY_NOTICES.txt"):
                        self.assertEqual(z.read(prefix + doc), (ROOT / doc).read_bytes())
                    self.assertEqual(z.read(prefix + "scripts/read_codebase.py"),
                                     (build.SOURCE / "scripts/read_codebase.py").read_bytes())
                    self.assertFalse(any(".example-data" in p or "tests/" in p for p in files))
                    self.assertEqual(entry["trigger"], "$read-codebase" if host == "codex" else "/read-codebase")
            with self.assertRaises(FileExistsError):
                build.write_packages(output)

    def test_license_required_before_writing_packages(self):
        with TemporaryDirectory(dir=ROOT) as tmp, patch.object(build, "ROOT", Path(tmp)):
            checkout = Path(tmp)
            shutil.copyfile(ROOT / "THIRD_PARTY_NOTICES.txt", checkout / "THIRD_PARTY_NOTICES.txt")
            output = checkout / "out"
            with self.assertRaises(FileNotFoundError):
                build.write_packages(output)
            self.assertFalse(output.exists())
            (checkout / "LICENSE").write_bytes(b"  \n")
            with self.assertRaisesRegex(ValueError, "Empty package document: LICENSE"):
                build.write_packages(output)
            self.assertFalse(output.exists())

    def test_allowlist_and_missing_references(self):
        with TemporaryDirectory(dir=ROOT) as temp:
            source = Path(temp) / "read-codebase"
            shutil.copytree(build.SOURCE, source)
            (source / "scripts/private.py").write_bytes(b"do not ship")
            with ZipFile(BytesIO(build.archive("codex", source))) as z:
                self.assertFalse(any(p.endswith("private.py") for p in z.namelist()))
            doc = source / "SKILL.md"
            doc.write_bytes(doc.read_bytes() + b"\n[broken](references/missing.md)\n")
            with self.assertRaises(ValueError):
                build.archive("codex", source)

    def test_missing_asset_rejected(self):
        with TemporaryDirectory(dir=ROOT) as temp:
            source = Path(temp) / "read-codebase"
            shutil.copytree(build.SOURCE, source)
            (source / "assets/viewer.js").unlink()
            with self.assertRaises((ValueError, FileNotFoundError)):
                build.archive("kiro", source)

    def test_staged_invocations(self):
        with TemporaryDirectory(dir=ROOT, prefix="P81 Ω ") as temp:
            base = Path(temp)
            root = base / "selected project"
            root.mkdir()
            (root / "example.py").write_text("def run(): return 1\n")
            for host, parent in PATHS.items():
                with self.subTest(host=host):
                    package = base / host
                    with ZipFile(BytesIO(build.archive(host))) as z:
                        z.extractall(package)
                    skill = package / parent / "read-codebase"
                    helper = skill / "scripts/host_request.py"
                    trigger = "$read-codebase" if host == "codex" else "/read-codebase"
                    cmd = [sys.executable, "-I", "-B", "-S", str(helper), "--root", str(root),
                           "--output", str(base / "private data"), "--check"]
                    for raw, action in [(trigger, "read"), (trigger + " update", "update"),
                                           (' ask "Ω & --root ignored" --at S001', "ask")]:
                        p = subprocess.run(cmd, cwd=root, input=raw.encode(),
                                           capture_output=True, timeout=30)
                        self.assertEqual(p.returncode, 0, p.stderr)
                        data = json.loads(p.stdout)["data"]
                        self.assertFalse(data["executed"])
                        self.assertEqual(data["action"], action)
                    for bad in (b"", b"/read", b"/update", b"\xff", b"x" * 65537):
                        p = subprocess.run(cmd[:-1], cwd=root, input=bad, capture_output=True, timeout=30)
                        self.assertEqual(p.returncode, 1)
                        self.assertEqual(json.loads(p.stdout)["diagnostics"][0]["code"], "INVALID_ARGUMENT")
                    self.assertFalse((base / "private data").exists())
            self.assertEqual([p.name for p in root.iterdir()], ["example.py"])
