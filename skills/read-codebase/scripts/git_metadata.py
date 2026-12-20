"""Best-effort local Git refs. Never run Git, follow gitdir redirects or inspect config."""
from pathlib import Path
import re
import stat

from inventory import link, read_bytes


def metadata_file(root, relative, limit=4096):
    folder = root
    parts = Path(relative).parts
    for part in (".git", *parts[:-1]):
        folder /= part
        info = folder.lstat()
        if link(info) or not stat.S_ISDIR(info.st_mode):
            raise ValueError("unsupported metadata directory")
    path = folder / parts[-1]
    info = path.lstat()
    if link(info) or info.st_nlink != 1 or not stat.S_ISREG(info.st_mode):
        raise ValueError("unsupported metadata file")
    return read_bytes(path, info, root, limit).decode("utf-8").strip()


def oid(value):
    if not re.fullmatch(r"[0-9a-f]{40}(?:[0-9a-f]{24})?", value):
        raise ValueError("bad object id")
    return value


def current(root):
    try:
        try:
            (root / ".git").lstat()
        except FileNotFoundError:
            return "local", None
        head = metadata_file(root, "HEAD")
        prefix = "ref: refs/heads/"
        if not head.startswith(prefix):
            value = oid(head)
            return "detached/" + value, dict(branch=None, head=value, dirty=None)
        branch = head[len(prefix):]
        if (not branch.isprintable() or any(c in branch for c in " \\:~^?*[")
                or any(not p or p.startswith(".") or p.endswith(".") or Path(p).is_reserved()
                       for p in branch.split("/"))):
            raise ValueError("unsafe ref")
        ref = "refs/heads/" + branch
        try:
            value = oid(metadata_file(root, ref))
        except FileNotFoundError:
            value = None  # A newly created branch may have no commits.
            try:
                packed = metadata_file(root, "packed-refs", 4 * 1024 * 1024)
            except FileNotFoundError:
                packed = ""
            for line in packed.splitlines():
                sha, _, key = line.partition(" ")
                if key == ref:
                    value = oid(sha)
                    break
        return "branch/" + branch, dict(branch=branch, head=value, dirty=None)
    except (OSError, ValueError, RuntimeError):
        # Do not silently join a known branch or a non-Git local history.
        return "git-unresolved", dict(branch=None, head=None, dirty=None)
