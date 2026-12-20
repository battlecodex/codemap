"""Build and exercise the six packages in a new checkout with only declared inputs."""
import json
from pathlib import Path
import platform
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "adapters"))
import build_packages as build

CHECKS = ("docs/verification/P9.3/check_packages.py", "docs/verification/P8.2/check_coexistence.py",
          "docs/verification/P8.3/matrix.py")


def main():
    start = monotonic()
    sources = ["LICENSE", "THIRD_PARTY_NOTICES.txt", "adapters/build_packages.py", "adapters/install.py",
               "adapters/host_request.py", "adapters/opencode.md", "skills/read-codebase/agents/openai.yaml",
               "tests/ticket_fixture.py", *CHECKS]
    sources.extend("skills/read-codebase/" + name for name in build.CORE)
    print(platform.system(), platform.machine(), platform.python_version(), flush=True)
    with TemporaryDirectory(dir=ROOT, prefix="P94-clean-") as tmp:
        base = Path(tmp).resolve()
        for relative in sources:
            target = base / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(build.read_file(ROOT, relative))
        print("PASS clean input files", len(sources), "no prebuilt packages", flush=True)
        for task in ("adapters/build_packages.py", *CHECKS):
            result = subprocess.run([sys.executable, "-I", "-B", task], cwd=base, timeout=600,
                                    capture_output=True)
            if result.returncode or result.stderr:
                raise SystemExit(f"Failed {task}, exit {result.returncode}. Run separately for diagnostics.")
            print(result.stdout.decode("utf8").strip(), flush=True)
        manifest = json.loads((base / "dist/manifest.json").read_bytes())
        reference = json.loads((ROOT / "docs/verification/P9.3/manifest.json").read_bytes())
        if manifest["packages"].keys() != reference["packages"].keys():
            raise SystemExit("Unexpected host set")
        for key, host in manifest["packages"].items():
            # Compressed bytes can depend on Python/zlib and checkout EOL.
            known = reference["packages"][key]
            if {**host, "sha256": known["sha256"]} != known:
                raise SystemExit("Changed host layout")
        print("Matches P9.3 Windows manifest including digests", manifest == reference)
        expected = set(sources) | {"dist/manifest.json"} | {
            "dist/" + host["archive"] for host in manifest["packages"].values()}
        if {p.relative_to(base).as_posix() for p in base.rglob("*") if p.is_file()} != expected:
            raise SystemExit("Unexpected file after package checks")
        if any((base / name).read_bytes() != build.read_file(ROOT, name) for name in sources):
            raise SystemExit("Input changed during package checks")
    print("PASS clean package rehearsal, seconds", round(monotonic() - start, 2))


if __name__ == "__main__":
    main()
