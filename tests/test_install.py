"""Exercise the installer in disposable homes only, without running host clients."""
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "adapters"))
import build_packages as build
import install


def files(folder):
    return {p.relative_to(folder).as_posix(): (sha256(p.read_bytes()).hexdigest(), p.stat().st_mtime_ns)
            for p in folder.rglob("*") if p.is_file()}


def seed(path, value=b"user file\n"):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(value)


class InstallationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory(dir=ROOT, prefix="P82 packages ")
        cls.addClassCleanup(tmp.cleanup)
        cls.dist = Path(tmp.name) / "dist"
        build.write_packages(cls.dist)
        # Build a different, earlier fixture with its own trusted checkout and CLI.
        cls.old = Path(tmp.name) / "previous"
        for name in build.PACKAGE_DOCS:
            seed(cls.old / name, (ROOT / name).read_bytes())
        for name in ("install.py", "build_packages.py", "opencode.md", "host_request.py"):
            seed(cls.old / "adapters" / name, (ROOT / "adapters" / name).read_bytes())
        source = cls.old / "skills/read-codebase"
        shutil.copytree(build.SOURCE, source)
        with (source / "SKILL.md").open("ab") as f:
            f.write(b"\nPrevious fixture revision.\n")
        with (cls.old / "adapters/opencode.md").open("ab") as f:
            f.write(b"\nPrevious command revision.\n")
        subprocess.run([sys.executable, "-I", "-B", str(cls.old / "adapters/build_packages.py")],
                       cwd=cls.old, check=True, capture_output=True, timeout=60)

    def setUp(self):
        tmp = TemporaryDirectory(dir=ROOT, prefix="P82 Ω ")
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.home = self.base / "test profile"
        self.home.mkdir()

    def cli(self, key, action, *, apply=True, old=False, error=False):
        src = self.old if old else ROOT
        cmd = [sys.executable, "-I", "-B", str(src / "adapters/install.py"), action,
               "--host", key, "--home", str(self.home)]
        if not old and action != "uninstall":
            cmd += ["--dist", str(self.dist)]
        if apply:
            cmd += ["--apply"]
        result = subprocess.run(cmd, capture_output=True, timeout=30, cwd=self.base)
        self.assertEqual(result.returncode, int(error), (result.stdout, result.stderr))
        data = json.loads(result.stdout)
        self.assertEqual(data["trigger"], build.HOSTS[key].trigger)
        self.assertFalse(data["aliases"])
        if not error:
            self.assertEqual(data["changed"], apply and data["action"] not in ("unchanged", "absent"))
        return data["action"]

    def test_clean_reinstall_uninstall(self):
        for key, host in build.HOSTS.items():
            with self.subTest(host=key):
                self.home = self.base / key
                self.home.mkdir()
                skill = self.home / host.skill
                self.assertEqual(self.cli(key, "install", apply=False), "install")
                self.assertEqual(list(self.home.iterdir()), [])
                self.assertEqual(self.cli(key, "install"), "install")
                original = files(self.home)
                self.assertTrue((skill / "SKILL.md").is_file())
                for doc in build.PACKAGE_DOCS:
                    self.assertEqual((skill / doc).read_bytes(), (ROOT / doc).read_bytes())
                self.assertEqual((self.home / build.COMMAND).exists(), key == "opencode")
                self.assertEqual(self.cli(key, "install"), "unchanged")
                self.assertEqual(self.cli(key, "uninstall", apply=False), "uninstall")
                self.assertEqual(files(self.home), original)
                self.assertEqual(self.cli(key, "uninstall"), "uninstall")
                self.assertFalse(skill.exists())
                self.assertEqual(files(self.home), {})
                self.assertEqual(self.cli(key, "uninstall"), "absent")

    def test_upgrade_with_aliases_and_saved_history(self):
        for key, host in build.HOSTS.items():
            with self.subTest(host=key):
                self.home = self.base / key
                skill = self.home / host.skill
                for alias in ("read", "update"):
                    seed(skill.parent / alias / "SKILL.md")
                    seed(skill.parents[1] / "commands" / (alias + ".md"))
                seed(skill.parents[1] / "config.json", b'{"aliases":["/read","/update"]}')
                keep = files(self.home)
                project, data = self.base / "project", self.home / "saved data"
                seed(project / "example.py", b"def load(): return 42\n")

                def request(text, code=0):
                    args = [sys.executable, "-I", "-B", str(skill / "scripts/host_request.py"),
                            "--root", str(project), "--output", str(data)]
                    proc = subprocess.run(args, cwd=self.base, input=text.encode(), capture_output=True, timeout=30)
                    self.assertEqual(proc.returncode, code, proc.stdout)
                    return json.loads(proc.stdout)

                self.cli(key, "install", old=True)
                self.assertIn(b"Previous fixture", (skill / "SKILL.md").read_bytes())
                for alias in ("/read", "/update"):
                    self.assertEqual(request(alias, 1)["diagnostics"][0]["code"], "INVALID_ARGUMENT")
                self.assertFalse(data.exists())
                self.assertEqual(request(host.trigger + " read")["data"]["manifest"]["snapshot"], "S001")
                saved = files(self.home)
                self.assertEqual(self.cli(key, "install", error=True), "upgrade_required")
                self.assertEqual(self.cli(key, "upgrade", apply=False), "upgrade")
                self.assertEqual(files(self.home), saved)
                self.assertEqual(self.cli(key, "upgrade"), "upgrade")
                self.assertNotIn(b"Previous fixture", (skill / "SKILL.md").read_bytes())
                if key == "opencode":
                    self.assertEqual((self.home / build.COMMAND).read_bytes(), (ROOT / "adapters/opencode.md").read_bytes())
                self.assertEqual(self.cli(key, "upgrade"), "unchanged")
                self.assertEqual(request(host.trigger + " update")["data"]["manifest"]["snapshot"], "S002")
                history = files(data)
                self.assertTrue(history)
                # An earlier trusted checkout can restore its managed package.
                self.assertEqual(self.cli(key, "upgrade", apply=False, old=True), "upgrade")
                self.assertEqual(self.cli(key, "upgrade", old=True), "upgrade")
                self.assertIn(b"Previous fixture", (skill / "SKILL.md").read_bytes())
                self.assertEqual(request(host.trigger + " history")["data"]["active"], "S002")
                self.assertEqual(files(data), history)
                self.assertEqual(self.cli(key, "upgrade"), "upgrade")
                self.cli(key, "uninstall")
                self.assertFalse(skill.exists())
                self.assertEqual(files(data), history)
                self.assertEqual({p: v for p, v in files(self.home).items() if not p.startswith("saved data/")}, keep)
                self.cli(key, "install")
                self.assertEqual(request(host.trigger + " diff S001 S002")["status"], "ok")
                self.cli(key, "uninstall")

    def test_unmanaged_names_and_local_edits(self):
        for key, host in build.HOSTS.items():
            with self.subTest(host=key):
                home = self.base / key
                entry = home / host.skill / "SKILL.md"
                seed(entry)
                self.refuse_all(home, key)
                home = self.base / ("managed " + key)
                home.mkdir()
                install.manage(home, key, "install", self.dist, True)
                seed(home / host.skill / "SKILL.md", b"edited locally")
                self.refuse_all(home, key)

    def refuse_all(self, home, key):
        before = files(home)
        for action in ("install", "upgrade", "uninstall"):
            with self.assertRaises(install.Conflict):
                install.manage(home, key, action, self.dist, True)
            self.assertEqual(files(home), before)

    def test_opencode_command_and_additions(self):
        key = "opencode"
        skill = self.home / build.HOSTS[key].skill
        seed(self.home / build.COMMAND)
        self.refuse_all(self.home, key)
        self.assertFalse(skill.exists())
        for i, name in enumerate([build.COMMAND, str(skill.relative_to(self.home) / "notes.txt"),
                                  str(skill.relative_to(self.home) / install.RECEIPT)]):
            home = self.base / str(i)
            home.mkdir()
            install.manage(home, key, "install", self.dist, True)
            seed(home / name)
            self.refuse_all(home, key)

    def test_damaged_package_and_linked_files(self):
        key = "codex"
        dist = self.base / "bad"
        shutil.copytree(self.dist, dist)
        archive = dist / "read-codebase-codex.zip"
        archive.write_bytes(archive.read_bytes() + b"corrupt")
        with self.assertRaises(install.Conflict):
            install.manage(self.home, key, "install", dist, True)
        self.assertEqual(list(self.home.iterdir()), [])
        install.manage(self.home, key, "install", self.dist, True)
        other = self.base / "external"
        other.hardlink_to(self.home / build.HOSTS[key].skill / "SKILL.md")
        self.refuse_all(self.home, key)

    def test_interrupted_transaction_and_redirected_parent(self):
        from privacy_fixture import link_folder

        key = "codex"
        txn = self.home / ".read-codebase-codex.txn"
        seed(txn / "backup" / "SKILL.md")
        self.refuse_all(self.home, key)
        other = self.base / "second profile"
        other.mkdir()
        target = self.base / "unrelated"
        seed(target / "keep")
        before = files(target)
        link_folder(other / ".agents", target)
        self.refuse_all(other, key)
        self.assertEqual(files(target), before)
        self.assertEqual(list(target.iterdir()), [target / "keep"])

    def test_ignore_unowned_contents_and_missing_files(self):
        key = "kiro"
        skill = self.home / build.HOSTS[key].skill
        install.manage(self.home, key, "install", self.dist, True)
        (skill / "scripts/host_request.py").unlink()
        self.refuse_all(self.home, key)
        other = self.base / "new profile"
        other.mkdir()
        install.manage(other, key, "install", self.dist, True)
        extra = other / build.HOSTS[key].skill / "user-notes.txt"
        seed(extra)
        original = Path.read_bytes

        def guard(path):
            self.assertNotEqual(path, extra)
            return original(path)

        with patch.object(Path, "read_bytes", guard), self.assertRaises(install.Conflict):
            install.manage(other, key, "uninstall", self.dist, True)
        self.assertEqual(extra.read_bytes(), b"user file\n")

    def test_failed_second_publish_restores_skill_and_command(self):
        for old in (False, True):
            with self.subTest(previous=old):
                self.home = self.base / str(old)
                self.home.mkdir()
                seed(self.home / "config.json")
                if old:
                    self.cli("opencode", "install", old=True)
                before = files(self.home)
                publish = install.publish

                def fail_command(source, target):
                    if target == self.home / build.COMMAND:
                        raise OSError("simulated command write failure")
                    publish(source, target)

                with patch.object(install, "publish", fail_command), self.assertRaises(OSError):
                    install.manage(self.home, "opencode", "upgrade" if old else "install", self.dist, True)
                self.assertEqual(files(self.home), before)
                self.assertEqual((self.home / build.HOSTS["opencode"].skill).exists(), old)
                self.assertFalse(any(p.name.startswith(".read-codebase-") for p in self.home.iterdir()))


if __name__ == "__main__":
    unittest.main()
