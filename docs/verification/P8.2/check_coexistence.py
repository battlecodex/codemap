"""Install all six trusted local packages into one disposable profile and remove one at a time."""
import json
from pathlib import Path
from subprocess import run
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[3]


def main():
    packages = json.loads((ROOT / "dist/manifest.json").read_bytes())["packages"]
    assert set(packages) == {"antigravity", "claude-code", "codex", "hermes", "kiro", "opencode"}
    with TemporaryDirectory(dir=ROOT, prefix="P82 combined ") as tmp:
        home = Path(tmp)

        def command(key, op):
            args = [sys.executable, "-I", "-B", str(ROOT / "adapters/install.py"), op,
                    "--home", tmp, "--host", key, "--apply"]
            result = run(args, capture_output=True, check=True, cwd=home, timeout=30)
            assert json.loads(result.stdout)["changed"]

        def verify():
            for other, entry in packages.items():
                assert (home / entry["skill"] / "SKILL.md").exists() == (other in active)
                if entry["command"]:
                    assert (home / entry["command"]).exists() == (other in active)

        for key in packages:
            command(key, "install")
        active = set(packages)
        verify()
        print("PASS six local dist packages installed in one synthetic home")
        for key in sorted(packages):
            command(key, "uninstall")
            active.remove(key)
            verify()
            print("PASS removed", key, "remaining skills", len(active))
        assert not any(p.is_file() for p in home.rglob("*"))
        print("PASS no files left in synthetic home")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions")
    main()
