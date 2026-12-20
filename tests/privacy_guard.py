"""Process-local audit hook for synthetic P7.4 CLI calls. Never change host network settings."""
import os
from pathlib import Path
import runpy
import socket
import sys
from urllib.parse import urlsplit
from urllib.request import url2pathname

CLI = Path(__file__).resolve().parents[1] / "skills/read-codebase/scripts/read_codebase.py"
MUTATIONS = {"os.mkdir", "os.remove", "os.rmdir", "os.chmod", "os.truncate", "os.utime"}
PAIR = {"os.rename", "os.link", "os.symlink"}
FORBIDDEN = {".env", "credentials.json", "ignored.py", "oversize.ts", "alias.py", "linked.py", "external.py"}


def main():
    root = Path.cwd()
    outside = root.parent / "outside"
    blocked = []

    def deny(category):
        blocked.append(category)
        raise PermissionError("Blocked by offline test")

    def audit(event, args):
        if event.startswith("socket."):
            deny("network")
        if event in {"subprocess.Popen", "os.system", "os.exec", "os.spawn", "os.startfile"}:
            deny("execution")
        paths = ()
        if event == "open":
            paths = args[:1]
            write = args[2] & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_APPEND | os.O_TRUNC)
        elif event in MUTATIONS | PAIR or event == "sqlite3.connect":
            paths = args[:2] if event in PAIR else args[:1]
            write = True
        elif event in {"os.scandir", "os.listdir"}:
            paths = args[:1]
            write = False
        elif event == "exec":
            paths = (args[0].co_filename,)
            write = False
        for raw in paths:
            if not isinstance(raw, (str, bytes)) or os.fsdecode(raw).startswith("<"):
                continue
            if event == "sqlite3.connect" and os.fsdecode(raw).startswith("file:"):
                uri = urlsplit(os.fsdecode(raw))
                if uri.netloc:
                    deny("network")
                raw = url2pathname(uri.path)
            path = Path(os.path.abspath(os.fsdecode(raw)))
            if path.is_relative_to(outside) or path.is_relative_to(root / "escape"):
                deny("external")
            if path.is_relative_to(root):
                if write:
                    deny("write")
                if event == "exec":
                    deny("execution")
                if path.name in FORBIDDEN:
                    deny("excluded")

    sys.addaudithook(audit)
    if sys.argv[1:] == ["--policy-test"]:
        for probe in (socket.socket, lambda: sys.audit("open", str(root / "probe"), "w", os.O_WRONLY),
                      lambda: sys.audit("sqlite3.connect", (root / "probe.db").as_uri() + "?mode=rwc"),
                      lambda: sys.audit("subprocess.Popen", "probe", [], None, None),
                      lambda: sys.audit("open", str(root / ".env"), "r", os.O_RDONLY),
                      lambda: sys.audit("os.scandir", str(outside))):
            try:
                probe()
            except PermissionError:
                continue
            raise AssertionError("guard not active")
        if blocked != ["network", "write", "write", "execution", "excluded", "external"]:
            raise AssertionError("unexpected guard category")
        return
    sys.argv[0] = str(CLI)
    try:
        runpy.run_path(str(CLI), run_name="__main__")
    finally:
        if blocked:
            raise AssertionError("unexpected blocked operation: " + blocked[0])


if __name__ == "__main__":
    main()
