"""Read-only source inventory. Nothing in the target is imported or executed."""
from collections import Counter, deque
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import stat
import tomllib
from unicodedata import normalize

from ignore_rules import ignored, parse_rules

MAX_BYTES = 1024 * 1024
MAX_IGNORE_BYTES = 64 * 1024
PREVIEW_LIMITS = {"files": 64, "directories": 32, "depth": 2}
MANIFEST_NAMES = {"package.json", "requirements.txt", "pyproject.toml"}
CONTROL = (".gitignore", ".read-codebaseignore")
GENERATED = set("""
.git .svn .hg .read-codebase node_modules vendor bower_components .venv venv
__pycache__ .pytest_cache .mypy_cache .ruff_cache .cache .tox .gradle .turbo .next
.nuxt .output .svelte-kit build dist out target coverage .coverage logs tmp cache
""".split())
PRIVATE = set("""
.aws .ssh .gnupg .azure .kube .docker .npmrc .pypirc .netrc .git-credentials auth.json
.npm .terraform .vault .env .envrc .envdir upload uploads backup backups
dump dumps db_backup secrets credentials private_keys
""".split())
SENSITIVE = re.compile(
    r"(^|[._-])(env|envrc|secrets?|credentials?|passwords?|passwd|tokens?|"
    r"api[_-]?keys?|private[_-]?keys?|service[_-]?accounts?|id_(rsa|dsa|ed25519|ecdsa)|"
    r"backups?|dumps?)([._-]|$)"
)
PRIVATE_EXT = (".key", ".pem", ".pfx", ".p12", ".p8", ".jks", ".der", ".crt", ".cer",
               ".kdbx", ".gpg", ".pgp", ".keystore", ".tfstate", ".bak", ".bkp", ".dump")
BINARY_EXT = set("""
.png .jpg .jpeg .webp .gif .bmp .ico .pdf .docx .xlsx .zip .gz .tar .xz .rar .7z
.mp3 .mp4 .wav .woff .woff2 .ttf .exe .dll .so .pyc .pyd .class .jar .bin .wasm
""".split())
LANGUAGES = {
    ".py": "Python", ".pyi": "Python", ".ts": "TypeScript", ".tsx": "TSX",
    ".js": "JavaScript", ".jsx": "JSX", ".cjs": "JavaScript", ".mjs": "JavaScript",
    ".mts": "TypeScript", ".cts": "TypeScript", ".vue": "Vue", ".svelte": "Svelte",
    ".go": "Go", ".rs": "Rust", ".java": "Java", ".kt": "Kotlin", ".cs": "C#",
    ".php": "PHP", ".rb": "Ruby", ".dart": "Dart", ".swift": "Swift", ".c": "C",
    ".cpp": "C++", ".h": "C/C++", ".sh": "Shell", ".ps1": "PowerShell",
    ".css": "CSS", ".scss": "SCSS", ".html": "HTML", ".sql": "SQL",
    ".md": "Markdown", ".txt": "Text", ".json": "JSON", ".jsonc": "JSONC",
    ".yaml": "YAML", ".yml": "YAML", ".toml": "TOML", ".xml": "XML", ".ini": "INI",
}
NAMED = {"dockerfile": "Dockerfile", "makefile": "Makefile", "go.mod": "Go module"}
JS_STACK = {"next": "Next.js", "react": "React", "vue": "Vue", "vite": "Vite",
            "svelte": "Svelte", "express": "Express", "@angular/core": "Angular",
            "typescript": "TypeScript", "nuxt": "Nuxt", "@nestjs/core": "NestJS"}
PY_STACK = {"fastapi": "FastAPI", "flask": "Flask", "django": "Django",
            "sqlalchemy": "SQLAlchemy", "pydantic": "Pydantic", "pytest": "pytest"}


def name_key(name):
    return normalize("NFC", name).casefold()


def excluded(name, directory):
    if name in PRIVATE or SENSITIVE.search(name) or name.endswith(PRIVATE_EXT):
        return "private"
    if name in GENERATED or name.endswith((".min.js", ".min.css", ".map")):
        return "generated"
    if not directory:
        if re.search(r"\.(db|db3|sqlite3?|mdb|accdb)([-.]|$)", name):
            return "database"
        if name.endswith((".sql.gz", ".sql.zip", ".sql.bz2", ".sql.xz")):
            return "database"
        if Path(name).suffix in BINARY_EXT:
            return "binary"
    return None


def link(info):
    return stat.S_ISLNK(info.st_mode) or bool(
        getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def check_identity(path, previous, root):
    current = path.lstat()
    if link(current) or not os.path.samestat(previous, current):
        raise OSError("entry changed")
    if not path.resolve(strict=True).is_relative_to(root):
        raise OSError("outside root")


def read_bytes(path, info, root, limit):
    """Guard against replaced entries and bound reads even when a file grows."""
    check_identity(path, info, root)
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
    with os.fdopen(os.open(path, flags | getattr(os, "O_NONBLOCK", 0)), "rb") as stream:
        actual = os.fstat(stream.fileno())
        if (not os.path.samestat(info, actual) or actual.st_nlink != 1
                or not stat.S_ISREG(actual.st_mode) or actual.st_size > limit):
            raise OSError("unsafe file")
        content = stream.read(limit + 1)
        final = os.fstat(stream.fileno())
        if len(content) != info.st_size or len(content) > limit or final.st_mtime_ns != info.st_mtime_ns:
            raise OSError("input changed")
        return content


def stack_names(name, text):
    """Report allowlisted declaration names only. Never follow requirement URLs."""
    if name == "package.json":
        doc = json.loads(text)
        groups = [doc.get(section, {}) for section in
                  ("dependencies", "devDependencies", "optionalDependencies", "peerDependencies")]
        if any(not isinstance(group, dict) for group in groups):
            raise ValueError("invalid dependency map")
        return {JS_STACK[key] for group in groups for key in group if key in JS_STACK}
    if name == "requirements.txt":
        deps = text.splitlines()
    elif name == "pyproject.toml":
        doc = tomllib.loads(text)
        deps = doc.get("project", {}).get("dependencies", [])
        if not isinstance(deps, list):
            raise ValueError("invalid dependency list")
        deps = deps + list(doc.get("tool", {}).get("poetry", {}).get("dependencies", {}).keys())
    else:
        return set()
    found = set()
    for dep in deps:
        match = re.match(r"\s*([a-z0-9_.-]+)(?=\s|$|[\[<>=!~@;])", dep.lower())
        if match and match[1] in PY_STACK:
            found.add(PY_STACK[match[1]])
    return found


def directory_rules(folder, names, rules, depth, root, fingerprints):
    result = list(rules)
    for control in CONTROL:
        for name in names:
            if name_key(name) != control:
                continue
            path = folder / name
            info = path.lstat()
            if link(info) or not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise OSError("unsafe ignore file")
            data = read_bytes(path, info, root, MAX_IGNORE_BYTES)
            local = list(parse_rules(data.decode("utf-8-sig"), depth))
            if fingerprints is not None and local:
                fingerprints.append((path.relative_to(root).as_posix(), local))
            result.extend(local)
            if len(result) > 4096:
                raise ValueError("too many ignore rules")
    return tuple(result)


def error_result():
    return dict(schema=1, operation="inventory", status="error", data=None,
                diagnostics=[dict(code="INVENTORY_UNAVAILABLE",
                                  message="Cannot safely enumerate root or read its ignore rules.")])


def scan(root, *, fingerprints=None, preview=False, inspect_source=None, exclusions=None):
    """Return a deterministic inventory envelope without storing source text."""
    def exclude_path(relative, reason):
        # A newly unreadable path must not become a spurious deletion. Keep
        # names out of reports and storage, including names with surrogate bytes.
        if exclusions is not None:
            exclusions.append((sha256(os.fsencode(relative.as_posix())).hexdigest(), reason))

    try:
        root = Path(root).resolve(strict=True)
        pending = deque([(root, root.lstat(), ())])
    except (OSError, RuntimeError):
        return error_result()
    files, stack = [], []
    skipped, pruned, issues = Counter(), Counter(), Counter()
    failed = reads = 0
    directories = 1
    truncated = set()
    while pending:
        folder, before, inherited = pending.popleft() if preview else pending.pop()
        try:
            check_identity(folder, before, root)
            with os.scandir(folder) as entries:
                names = sorted(entry.name for entry in entries)
            counts = Counter(map(name_key, names))
            if any(counts[key] > 1 for key in CONTROL):
                raise ValueError("ambiguous ignore file")
            rules = directory_rules(folder, names, inherited, len(folder.relative_to(root).parts), root,
                                    fingerprints)
        except (OSError, ValueError, RuntimeError):
            if folder == root:
                return error_result()
            issues["unreadable_directory_or_rules"] += 1
            pruned["unavailable"] += 1
            continue

        if preview:
            names.sort(key=lambda name: name_key(name) not in MANIFEST_NAMES)
        for name in names:
            path = folder / name
            key = name_key(name)
            rel = path.relative_to(root)
            try:
                info = path.lstat()
            except OSError:
                issues["unavailable_entry"] += 1
                continue
            if link(info):
                exclude_path(rel, "link")
                pruned["link"] += 1
                continue
            directory = stat.S_ISDIR(info.st_mode)
            if not directory and not stat.S_ISREG(info.st_mode):
                exclude_path(rel, "special")
                pruned["special"] += 1
                continue
            bucket = pruned if directory else skipped
            reason = excluded(key, directory)
            if key in CONTROL:
                reason = "ignore_config"
            if not reason and ignored(rules, rel.parts, directory):
                reason = "ignored"
            if reason:
                bucket[reason] += 1
                continue
            if counts[key] > 1 or "\\" in name or ":" in name or not name.isprintable():
                problem = "collision" if counts[key] > 1 else "unsafe_name"
                issues[problem] += 1
                bucket[problem] += 1
                continue
            if directory:
                if preview and len(rel.parts) > PREVIEW_LIMITS["depth"]:
                    truncated.add("depth")
                    pruned["preview_depth"] += 1
                    continue
                if preview and directories >= PREVIEW_LIMITS["directories"]:
                    truncated.add("directories")
                    pruned["preview_directories"] += 1
                    continue
                pending.append((path, info, rules))
                directories += 1
                continue
            language = NAMED.get(key) or LANGUAGES.get(path.suffix.lower())
            if info.st_nlink != 1:
                exclude_path(rel, "hardlink")
                skipped["hardlink"] += 1
                continue
            if not language:
                skipped["unsupported"] += 1
                continue
            if info.st_size > MAX_BYTES:
                exclude_path(rel, "oversize")
                skipped["oversize"] += 1
                continue
            if preview and reads >= PREVIEW_LIMITS["files"]:
                truncated.add("files")
                skipped["preview_files"] += 1
                continue
            reads += 1
            try:
                content = read_bytes(path, info, root, MAX_BYTES)
            except (OSError, RuntimeError):
                issues["unreadable_or_changed"] += 1
                failed += 1
                continue
            if b"\0" in content:
                exclude_path(rel, "binary")
                skipped["binary"] += 1
                continue
            raw_hash = sha256(content).hexdigest() if fingerprints is not None else None
            try:
                text = content.decode("utf-8-sig")
            except UnicodeError:
                exclude_path(rel, "encoding")
                skipped["encoding"] += 1
                continue
            relative = rel.as_posix()
            entry = dict(path=relative, language=language, size=len(content))
            if raw_hash is not None:
                entry.update(hash=raw_hash, state="parsed", reason=None)
            files.append(entry)
            if inspect_source is not None:
                inspect_source(entry, text)
            try:
                for framework in sorted(stack_names(key, text)):
                    stack.append(dict(name=framework, evidence=relative))
            except (ValueError, AttributeError, TypeError, RecursionError):
                issues["invalid_manifest"] += 1

    if failed and not files:
        return error_result()
    eligible = len(files) + failed
    coverage = dict(found=eligible + sum(skipped.values()), eligible=eligible, parsed=len(files),
                    failed=failed, skipped=dict(skipped))
    files.sort(key=lambda f: f["path"])
    stack.sort(key=lambda item: (item["name"], item["evidence"]))
    data = dict(complete=not issues, files=files, stack=stack, coverage=coverage,
                languages=dict(Counter(f["language"] for f in files)), pruned=dict(pruned),
                issues=dict(issues), max_bytes=MAX_BYTES)
    if preview:
        data.update(complete=False, limits=dict(PREVIEW_LIMITS), truncated=sorted(truncated))
    diagnostics = [dict(code="INCOMPLETE_INVENTORY", message="Some inputs could not be verified.")] if issues else []
    return dict(schema=1, operation="inventory", status="partial" if issues else "ok",
                data=data, diagnostics=diagnostics)
