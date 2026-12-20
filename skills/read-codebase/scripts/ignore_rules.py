"""Local, directory-scoped ignore rules. No Git executable or global config."""
from fnmatch import fnmatchcase
import os
import re
from typing import NamedTuple


class Rule(NamedTuple):
    depth: int
    pattern: tuple[str, ...]
    basename: bool
    directory: bool
    exclude: bool

    def matches(self, parts, directory):
        if self.directory and not directory:
            return False
        if self.basename:
            return fnmatchcase(parts[-1], self.pattern[0])
        # Positions reachable after each pattern component. A trailing /**
        # matches descendants but never prunes its own parent.
        names = parts[self.depth:]
        positions = {0}
        for i, pattern in enumerate(self.pattern):
            if not positions:
                return False
            if pattern == "**":
                start = min(positions) + int(i == len(self.pattern) - 1)
                positions = range(start, len(names) + 1)
            else:
                positions = {j + 1 for j in positions
                             if j < len(names) and fnmatchcase(names[j], pattern)}
        return len(names) in positions


def fold(text):
    return text.lower() if os.name == "nt" else text


def parse_rules(text, depth):
    if "\0" in text:
        raise ValueError("binary ignore file")
    for line in text.split("\n"):
        line = line.rstrip("\r")
        trimmed = line.rstrip(" ")
        line = trimmed + " " if trimmed.endswith("\\") and trimmed != line else trimmed
        if not line or line.startswith("#"):
            continue
        exclude = not line.startswith("!")
        if not exclude:
            line = line[1:]
        directory = line.endswith("/")
        if directory:
            line = line[:-1]
        basename = "/" not in line
        line = line.removeprefix("/")
        if not line:
            continue
        if len(line) > 4096:
            raise ValueError("ignore pattern too long")
        # Preserve escaped glob characters as literals for fnmatchcase.
        line = re.sub(r"\\(.)", lambda m: {"*": "[*]", "?": "[?]", "[": "[[]"}
                      .get(m[1], m[1]), line)
        yield Rule(depth, tuple(fold(line).split("/")), basename, directory, exclude)


def ignored(rules, parts, directory):
    if not rules:
        return False
    names = tuple(map(fold, parts))
    for rule in reversed(rules):
        if rule.matches(names, directory):
            return rule.exclude
    return False
