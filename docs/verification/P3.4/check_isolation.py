"""Exercise the scan guard in a disposable interpreter, including swallowed exceptions."""
from pathlib import Path
import sqlite3
import subprocess
import sys
import time
from tempfile import TemporaryDirectory
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tests"))
from equivalence import worker


def probe(folder):
    root = folder / "sample"
    root.mkdir()
    sample = root / "guard.py"
    sample.write_bytes(b"original")
    other = folder / "other.sqlite"

    def simulate(*args, **kwargs):
        try:
            sample.write_bytes(b"unexpected")
        except AssertionError:
            pass
        try:
            sqlite3.connect(other.as_uri(), uri=True).close()
        except AssertionError:
            pass

    # Substitute a test double for the CLI. The real audit hook must flag both
    # events even when the double catches exceptions and pretends to succeed.
    with patch("runpy.run_path", simulate):
        try:
            worker(root, folder / "reference", "read", "structural")
        except AssertionError as exc:
            if exc.args != (["open", "sqlite3.connect"],):
                raise
        else:
            raise AssertionError("missing isolation diagnostics")
    if sample.read_bytes() != b"original" or other.exists():
        raise AssertionError("guard detected an event too late")


if __name__ == "__main__":
    if sys.argv[1:] == ["--child"]:
        probe(Path.cwd())
    elif len(sys.argv) == 1:
        tmp = TemporaryDirectory(dir=ROOT, prefix="p34-audit-")
        try:
            subprocess.run([sys.executable, "-I", "-B", str(Path(__file__).resolve()), "--child"],
                           cwd=tmp.name, timeout=30, check=True)
        finally:
            # A recently unlinked file can briefly block a Windows directory removal.
            for attempt in range(5):
                try:
                    tmp.cleanup()
                    break
                except OSError as exc:
                    if getattr(exc, "winerror", None) != 145 or attempt == 4:
                        raise
                    time.sleep(0.1 * (attempt + 1))
        print("PASS blocked source write and unrelated SQLite index")
    else:
        raise SystemExit("Run without arguments.")
