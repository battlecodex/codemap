"""Local module lookup over inventory paths only. No filesystem or package loader."""
import json
import posixpath
import re
from unicodedata import normalize


class Unresolved(Exception):
    pass


def unique(values, kind):
    choices = set(values)
    if len(choices) != 1:
        raise Unresolved(("ambiguous_" if choices else "missing_") + kind)
    return choices.pop()


def join(base, part):
    if part.startswith("/") or "\\" in part or ":" in part or "\0" in part:
        raise Unresolved("outside_root")
    path = posixpath.normpath(posixpath.join(base, normalize("NFC", part)))
    if path == ".." or path.startswith("../"):
        raise Unresolved("outside_root")
    return "" if path == "." else path


def python_stem(path, spec):
    name = spec.lstrip(".")
    level = len(spec) - len(name)
    base = posixpath.dirname(path) if level else ""
    for _ in range(level - 1):
        base = join(base, "..")
    return join(base, name.replace(".", "/"))


def python_files(stem, modules):
    for suffix in (".py", ".pyi"):
        if stem and stem + suffix in modules:
            yield modules[stem + suffix]
        init = posixpath.join(stem, "__init__" + suffix)
        if init in modules:
            yield modules[init]


# Preserve quoted strings when stripping JSONC comments and trailing commas.
_STRING = r'"(?:[^"\\]|\\.)*"'
_COMMENTS = re.compile(_STRING + r"|//[^\n]*|/\*.*?\*/", re.S)
_COMMAS = re.compile(_STRING + r"|,(?=\s*[}\]])")


def distinct(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError
    return obj


def parse_config(text):
    try:
        clean = _COMMENTS.sub(lambda m: m[0] if m[0][0] == '"' else " ", text)
        clean = _COMMAS.sub(lambda m: m[0] if m[0] != "," else "", clean)
        cfg = json.loads(clean, object_pairs_hook=distinct)
        if not isinstance(cfg, dict) or "extends" in cfg:
            return None
        options = cfg.get("compilerOptions", {})
        paths = options.get("paths", {})
        base = options.get("baseUrl", ".")
        if not isinstance(base, str) or not isinstance(paths, dict):
            return None
        for pattern, targets in paths.items():
            if (pattern.count("*") > 1 or not isinstance(targets, list) or not targets or
                    any(not isinstance(t, str) or not t or t.count("*") > pattern.count("*")
                        for t in targets)):
                return None
        return base, paths
    except (ValueError, AttributeError, RecursionError):
        return None


def substitutions(paths, spec):
    if spec in paths:
        return paths[spec]
    matches = []
    for key in paths:
        prefix, star, suffix = key.partition("*")
        if (star and spec.startswith(prefix) and spec.endswith(suffix)
                and len(spec) >= len(prefix) + len(suffix)):
            matches.append((len(prefix), key, spec[len(prefix):len(spec)-len(suffix)]))
    if not matches:
        raise Unresolved("external_or_missing")
    best = max(size for size, _, _ in matches)
    key, value = unique(((key, value) for size, key, value in matches if size == best), "module")
    return [t.replace("*", value) for t in paths[key]]


def ts_stems(path, spec, configs, evidence):
    folder = posixpath.dirname(path)
    if spec in (".", "..") or spec.startswith(("./", "../")):
        return [join(folder, spec)]
    if spec.startswith("/"):
        raise Unresolved("outside_root")
    if spec.startswith("node:"):
        raise Unresolved("external_or_missing")
    while folder not in configs:
        if not folder:
            raise Unresolved("external_or_missing")
        folder = posixpath.dirname(folder)
    config, proof = configs[folder]
    evidence.update(proof)
    if config is None:
        raise Unresolved("unsupported_config")
    base, paths = config
    targets = substitutions(paths, spec)
    return [join(join(folder, base), target) for target in targets]


TS_EXTENSIONS = (".ts", ".tsx", ".mts", ".cts", ".d.ts")
SUBSTITUTIONS = {".js": (".ts", ".tsx", ".d.ts"), ".jsx": (".tsx", ".d.ts"),
                 ".mjs": (".mts", ".d.mts"), ".cjs": (".cts", ".d.cts")}


def ts_files(stem, modules):
    ext = posixpath.splitext(stem)[1]
    if ext in TS_EXTENSIONS:
        if stem in modules:
            yield modules[stem]
        return
    if ext in SUBSTITUTIONS:
        bases, suffixes = [stem[:-len(ext)]], SUBSTITUTIONS[ext]
    else:
        bases, suffixes = [stem, posixpath.join(stem, "index")], TS_EXTENSIONS
    for base in bases:
        for suffix in suffixes:
            if base and base + suffix in modules:
                yield modules[base + suffix]
