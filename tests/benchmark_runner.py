"""Single-pass structural CLI benchmark. Only freshly generated sources are writable."""
import argparse
from contextlib import closing
from hashlib import sha256
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import re
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
CLI = ROOT / "skills/read-codebase/scripts/read_codebase.py"
if __name__ == "__main__":
    sys.path.insert(0, str(HERE))
import benchmark_fixture as fixture


def require_equal(actual, expected, label):
    if actual != expected:
        raise AssertionError(label)


def edits(size):
    # All selected local files are in the final layer. Never overlap the earlier leaf edit.
    return {"leaf": [f"m{size-1:05d}.ts"],
            "percent": [f"m{i:05d}.ts" for i in range(size - 1 - size // 100, size - 1)],
            "hub": ["m00000.ts"], "global": ["tsconfig.json"]}


def validate_mode(case, size, mode, parsed, reused, reason):
    if case == "noop":
        expected = ("reuse", 0, size, None)
    elif case in ("leaf", "percent", "hub"):
        count = size // 100 if case == "percent" else 1
        expected = ("incremental", count, size - count, None)
    else:
        expected = ("full", size, 0, "GLOBAL_CHANGE" if case == "global" else None)
    require_equal((mode, parsed, reused, reason), expected, f"{case} cache: {mode}/{parsed}/{reused}/{reason}")


def fingerprint(root):
    """Keep input verification out of the timed CLI process."""
    result = {}
    with os.scandir(root) as entries:
        for item in entries:
            if not item.is_file(follow_symlinks=False):
                raise AssertionError("unexpected input entry")
            with open(item.path, "rb") as stream:
                result[item.name] = (item.stat().st_mtime_ns, sha256(stream.read()).digest())
    return result


def invoke(root, output, action, previous):
    cmd = [sys.executable, "-I", "-B", str(CLI), "--root", str(root), "--output", str(output),
           "--request", "/read-codebase " + action, "--format", "markdown"]
    if action == "read":
        cmd += ["--profile", "structural"]
    start = perf_counter_ns()
    p = subprocess.run(cmd, cwd=root, capture_output=True, timeout=900)
    wall = round((perf_counter_ns() - start) / 1e6, 3)
    if p.returncode or p.stderr or b"**ok**" not in p.stdout:
        raise AssertionError(f"{action} failed: {p.returncode}, {p.stdout[:180]!r}, {p.stderr[-200:]!r}")
    require_equal(fingerprint(root), previous, f"{action} modified the input")
    return wall, p.stdout.decode("utf8")


def inspect(output, expected):
    """Inspect committed records independently of the CLI, outside wall time."""
    path, = output.glob("*/index.sqlite")
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        active, = db.execute("SELECT snapshot FROM active WHERE lane='local'").fetchone()
        require_equal(active, expected, "wrong pointer")
        raw, checksum = db.execute("SELECT metadata,checksum FROM snapshots WHERE id=?", (active,)).fetchone()
        require_equal(sha256(raw).hexdigest(), checksum, "metadata checksum")
        meta = json.loads(raw)
        body, = db.execute("SELECT body FROM runs WHERE id=?", (meta["run"],)).fetchone()
        require_equal(sha256(body).hexdigest(), meta["run_hash"], "run checksum")
        objects, = db.execute("SELECT count(*) FROM objects").fetchone()
        payloads = {json.loads(r[0])["graph_hash"] for r in db.execute("SELECT metadata FROM snapshots")}
    identity = {k: meta[k] for k in ("manifest_hash", "config_hash", "graph_hash")}
    return identity, json.loads(body), dict(index_bytes=path.stat().st_size, objects=objects,
                                             graph_objects=len(payloads))


def run(size, progress=None):
    spec = fixture.Spec(size, "shared", 71, "typescript")
    matrix = json.loads((ROOT / "docs/verification/P7.1/matrix.json").read_bytes())
    expected, = [r for r in matrix if r["size"] == size and r["shape"] == spec.shape
                 and r["language"] == spec.language]
    plan = edits(size)
    rows = []
    with TemporaryDirectory(prefix="p72-", dir=ROOT) as temp:
        base = Path(temp)
        root, output = base / "source", base / "history"
        require_equal(fixture.generate(root, spec), expected, "fixture drift")
        current = fingerprint(root)
        digest = sha256()
        for path, (_, h) in sorted(current.items()):
            digest.update(path.encode() + b"\0" + h)
        require_equal(digest.hexdigest(), expected["files_sha256"], "input fingerprint")
        original = {}
        for seq, case in enumerate(["cold", "reread", "noop", *plan], 1):
            for name in plan.get(case, ()):
                path = root / name
                if case == "global":
                    with path.open("xb") as file:
                        file.write(b'{"compilerOptions":{"baseUrl":"."}}\n')
                else:
                    original[name] = path.read_bytes()
                    content = original[name].replace(b"return ", b"return 1 + ")
                    if content == original[name]:
                        raise AssertionError("no mutation")
                    path.write_bytes(content)
                current[name] = (path.stat().st_mtime_ns, sha256(path.read_bytes()).digest())
            action = "read" if seq <= 2 else "update"
            elapsed, text = invoke(root, output, action, current)
            version = f"S{seq:03d}"
            identity, record, storage = inspect(output, version)
            require_equal(record["base"], f"S{seq-1:03d}" if seq > 1 else None, "parent")
            metrics = record["metrics"]
            mode, reason = record["actual"], record["reason"]
            parsed, reused = metrics["parsed"], metrics.get("reused", 0)
            validate_mode(case, size, mode, parsed, reused, reason)
            hit = re.search(r"Potentially affected unchanged modules · (\d+)", text)
            affected = int(hit[1]) if hit else None
            if case == "hub" and (affected or 0) < expected["shared_users"]:
                raise AssertionError("missing shared consumers")
            if case in ("leaf", "percent", "noop"):
                require_equal(affected, 0, "unexpected dependents")
            if seq in (2, 3):
                require_equal(identity, rows[0]["identity"], "unchanged inputs")
                require_equal(storage["objects"], rows[0]["objects"], "duplicate stored payload")
            row = dict(case=case, snapshot=version, wall_ms=elapsed, core_ms=metrics["ms"], mode=mode,
                       parsed=parsed, reused=reused, reason=reason, affected=affected, identity=identity,
                       matches_full=True if seq in (2, 3) else None, **storage)
            rows.append(row)
            if progress:
                progress(case, elapsed)

        # Compare non-adjacent snapshots before the resolver profile changed.
        for case, action in (("diff", "diff S001 S006"), ("show", "show S001")):
            elapsed, text = invoke(root, output, action, current)
            require_equal(inspect(output, "S007")[0], rows[6]["identity"], "query moved the pointer")
            if case == "diff":
                modified = size // 100 + 2
                if "S001 → S006 · full" not in text or f"File changes · {modified}\n" not in text:
                    raise AssertionError("unexpected historical diff")
                rows.append(dict(case=case, wall_ms=elapsed, snapshots=["S001", "S006"], modified=modified))
            else:
                if "Historical snapshot S001" not in text or rows[0]["identity"]["graph_hash"] not in text:
                    raise AssertionError("historical graph mismatch")
                rows.append(dict(case=case, wall_ms=elapsed, snapshot="S001", active="S007"))
            if progress:
                progress(case, elapsed)

        # Reconstruct each exact point in reverse order. Independent empty stores cannot warm the timed runs.
        for row in reversed(rows[3:7]):
            case = row["case"]
            with TemporaryDirectory(dir=base) as control:
                invoke(root, Path(control), "read", current)
                full, _, _ = inspect(Path(control), "S001")
                require_equal(row["identity"], full, f"{case} differs from independent full read")
                row["matches_full"] = True
            for name in plan[case]:
                path = root / name
                if name in original:
                    path.write_bytes(original[name])
                    current[name] = (path.stat().st_mtime_ns, sha256(original[name]).digest())
                else:
                    path.unlink()
                    del current[name]
            if progress:
                progress("verified " + case, None)
    return dict(schema=1, fixture=expected, profile="structural", format="markdown", results=rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--size", type=int, choices=fixture.SIZES, required=True)
    args = parser.parse_args()

    def log(label, elapsed):
        print(label, f"{elapsed} ms" if elapsed is not None else "", file=sys.stderr, flush=True)

    report = run(args.size, log)
    report["environment"] = dict(os=platform.platform(), python=platform.python_version(),
                                 sqlite=sqlite3.sqlite_version, cpu_threads=os.cpu_count(),
                                 parsers={p: importlib.metadata.version(p) for p in
                                          ("tree-sitter", "tree-sitter-typescript")})
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
