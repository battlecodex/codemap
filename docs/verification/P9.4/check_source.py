"""Check the publication inventory without entering excluded local data directories."""
import argparse
import os
from fnmatch import fnmatchcase
from hashlib import sha256
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[3]
LIST = "docs/verification/P9.4/source-files.txt"
EXPORTS = "research/interop/P2.4/exports.sha256"
SKIP = (".git", ".example-data", ".venv", "dist", ".p*-probe", "P92-tickets-*", "P92-test-*",
        "P94-win-*", "P94-clean-*")
TEXT = {".md", ".py", ".yml", ".yaml", ".ps1", ".js", ".cjs", ".css", ".svg",
        ".html", ".json", ".txt", ".sha256"}
RULES = {
    "private path": r"(?i)(?:\b[a-z]:[/\\]+[\w.]|/(?:users|home|mnt/[a-z]|private/var/folders)/[^/\s]+|\\\\[a-z0-9.-]+\\[\w.$-]+\\)",
    "credential URL": r"(?i)\b[a-z][\w+.-]*://[^/\s:@]+:[^/\s@]+@",
    "private key": r"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----",
    "access token": r"(?:\bgh[pousr]_[A-Za-z0-9_]{20,}|\bgithub_pat_[A-Za-z0-9_]{30,}|\bsk-[\w-]{20,}|\bAKIA[A-Z0-9]{16}|\bxox[bpra]-[\w-]{12,}|\b(?i:bearer)\s+[\w.-]{16,})",
    "credential assignment": r"""(?i)\b(?:\w*_)?(?:token|password|passwd|secret|api_?key|access_key_id)["']?\s*[:=]\s*["']?[A-Za-z0-9+/._=-]{12,}""",
}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


# Only these literal examples are allowed, in the reviewed files where they occur.
EXAMPLES = {
    "docs/quickstart.md": {r"D:\contoh\toko", r"D:\indeks-lokal"},
    "docs/verification/P8.3/clients.py": {r"C:\Program Files\Git\bin\bash.exe"},
    "docs/verification/P5.1/check_limits.py": {"token=PRIVATE_SENTINEL"},
    "docs/verification/P5.2/check_backend.py": {"SECRET=PRIVATE_SENTINEL"},
    "docs/verification/P8.1/check_packages.py": {"SECRET=SYNTHETIC_MARKER"},
    "tests/frontend_fixture.py": {"token=PRIVATE_SENTINEL"},
    "tests/test_backend.py": {"token=PRIVATE_SENTINEL"},
    "tests/test_frontend.py": {"https://u:PRIVATE_SENTINEL@example.invalid/"},
    "tests/test_structural.py": {"https://user:PRIVATE_SENTINEL@example.invalid/"},
    "research/interop/P2.4/test_probe.py": {"C:/private.py"},
}


EXAMPLES["docs/verification/P9.4/check_source.py"] = set().union(*EXAMPLES.values())


def inspect_text(text, name=""):
    for literal in EXAMPLES.get(name, ()):
        # Keep a suffix visible to the detector if a sample token was extended.
        boundary = "" if literal.endswith("/") else r"(?![\w.+=-])"
        text = re.sub(re.escape(literal) + boundary, "", text)
    require("\0" not in text and not text.startswith("version https://git-lfs.github.com/spec/"), "binary or LFS pointer")
    for reason, pattern in RULES.items():
        require(not re.search(pattern, text), reason)


def inventory(root):
    """Only inspect directory metadata until the path set has been approved."""
    pending, names = [root], set()
    while pending:
        directory = pending.pop()
        for path in directory.iterdir():
            if directory == root and any(fnmatchcase(path.name, pattern) for pattern in SKIP):
                continue
            info = path.lstat()
            require(not stat.S_ISLNK(info.st_mode) and
                    not getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT, "link in source")
            if stat.S_ISDIR(info.st_mode):
                pending.append(path)
            else:
                require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, "special file or hard link")
                names.add(path.relative_to(root).as_posix())
    return names


def approved(root, found):
    require({LIST, EXPORTS} <= found, "missing publication inventory")
    entries = (root / LIST).read_text(encoding="utf8").splitlines()
    require(entries == sorted(set(entries)), "duplicate or unsorted entries")
    names = set(entries)
    for line in (root / EXPORTS).read_text(encoding="utf8").splitlines():
        checksum, basename = line.split("  ")
        require(re.fullmatch(r"[\w.-]+\.json", basename), "invalid research filename")
        name = str(PurePosixPath(EXPORTS).parent / "example" / basename)
        require(name not in names and name in found, "missing or duplicate research file")
        value = (root / name).read_bytes().replace(b"\r\n", b"\n")
        require(sha256(value).hexdigest() == checksum, "changed research export")
        names.add(name)
    require(len(names) == len(entries) + 3, "unexpected research inventory")
    require(names == found, f"unreviewed files {len(found - names)}, missing files {len(names - found)}")
    return sorted(names)


def check(root, tracked=False):
    names = approved(root, inventory(root))
    if tracked:
        require((root / ".git").exists(), "tracked check needs a Git checkout")
        output = subprocess.check_output(["git", "ls-files", "--cached", "-z"], cwd=root)
        require(sorted(p.decode("utf8") for p in output.split(b"\0") if p) == names,
                "Git index and publication list differ")
    images = {}
    for index, name in enumerate(names, 1):
        try:
            inspect_text(name)
            path = root / name
            content = path.read_bytes()
            if path.suffix == ".png":
                images[name] = sha256(content).hexdigest()
                continue
            require(path.suffix in TEXT or name in ("LICENSE", ".gitignore", ".gitattributes"), "unreviewed file type")
            inspect_text(content.decode("utf8"), name)
        except (UnicodeError, ValueError) as exc:
            reason = "invalid encoding" if isinstance(exc, UnicodeError) else str(exc)
            raise ValueError(f"publication entry {index} rejected ({reason})") from None
    reviewed = (root / "docs/verification/P9.4/screenshots.sha256").read_text(encoding="utf8")
    require(reviewed.splitlines() == [f"{h}  {p}" for p, h in images.items()], "review screenshots again")
    print("PASS source files", len(names), "text", len(names) - len(images), "reviewed images", len(images),
          "Git index", "matched" if tracked else "unchecked")
    return names


def rehearse(names):
    """Stage only the reviewed files in a disposable checkout. Never initialize the project."""
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_TERMINAL_PROMPT="0")
    with TemporaryDirectory(dir=ROOT, prefix="P94-clean-") as tmp:
        checkout = Path(tmp).resolve() / "candidate"
        checkout.mkdir()
        for name in names:
            target = checkout / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((ROOT / name).read_bytes())

        def git(*args):
            result = subprocess.run(["git", *args], env=env, cwd=checkout, capture_output=True, timeout=90)
            require(result.returncode == 0, "temporary Git operation failed")
            return result.stdout

        git("init", "--quiet", "--template=")
        require((checkout / ".git").is_dir(), "expected isolated Git checkout")
        git("add", "--all", "--", ".")
        require(sorted(p.decode("utf8") for p in git("ls-files", "--cached", "-z").split(b"\0") if p)
                == names, "temporary Git index differs")
        exported = Path(tmp).resolve() / "export"
        exported.mkdir()
        git("checkout-index", "--all", "--prefix=" + exported.as_posix() + "/")
        require(check(exported) == names, "export differs")
        for name in names:
            original = (ROOT / name).read_bytes()
            if not name.endswith(".png"):
                original = original.replace(b"\r\n", b"\n")
            require((exported / name).read_bytes() == original, "unexpected export change")
    print("PASS temporary Git index and exported file contents")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tracked", action="store_true", help="Also compare every Git index path in a checkout")
    parser.add_argument("--rehearse", action="store_true", help="Test staging in a temporary Git checkout only")
    options = parser.parse_args()
    files = check(ROOT, options.tracked)
    if options.rehearse:
        rehearse(files)
