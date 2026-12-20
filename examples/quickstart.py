"""Create a small, disposable two-snapshot example without reading a user project."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import mkdtemp

CLI = Path(__file__).resolve().parents[1] / "skills/read-codebase/scripts/read_codebase.py"


def main():
    if sys.version_info[:2] != (3, 12):
        raise SystemExit("Use Python 3.12 for this example.")
    base = Path(mkdtemp(prefix="read-codebase-demo-")).resolve()
    print("Demo folder  " + base.as_uri(), flush=True)
    shop = base / "shop"
    shop.mkdir()
    data = base / "data"

    def request(action, *flags):
        cmd = [sys.executable, "-I", "-B", "-S", str(CLI), "--root", str(shop),
               "--output", str(data), "--request", "-", *flags]
        result = subprocess.run(cmd, cwd=base, input=("/read-codebase " + action).encode(),
                                capture_output=True, timeout=60)
        if result.returncode:
            sys.stderr.buffer.write(result.stderr + result.stdout)
            raise SystemExit(result.returncode)
        return json.loads(result.stdout)["data"]

    checkout = shop / "checkout.py"
    checkout.write_bytes(b"def checkout(amount):\n    return amount\n")
    first = request("read", "--profile", "structural", "--save-reports")
    print(first["manifest"]["snapshot"], " checkout.py")

    (shop / "pricing.py").write_bytes(b"def discount(amount):\n    return amount // 10\n")
    checkout.write_bytes(b"from pricing import discount\n\ndef checkout(amount):\n    return amount - discount(amount)\n")
    second = request("update", "--save-reports")
    print(second["manifest"]["snapshot"], " checkout.py + pricing.py")

    diff = request("diff S001 S002", "--save-viewer")
    viewer = data / diff["project"] / diff["viewer"]
    if not viewer.is_file() or not any(change["entity"] == "edges" and change["kind"] == "added"
                                       and change["after"]["kind"] == "calls" for change in diff["structure"]):
        raise SystemExit("Expected a new call and a comparison viewer.")
    print("New inferred call  checkout() -> discount()")
    print("Open locally  " + viewer.as_uri())


if __name__ == "__main__":
    main()
