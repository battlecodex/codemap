"""Diagnostic replay, outside timed P7.2 samples. No changes to installed files."""
from collections import Counter
from contextlib import ExitStack
from functools import wraps
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "tests"))
import benchmark_fixture as fixture
import benchmark_runner as runner


def profile(root, output, action, size):
    sys.path.insert(0, str(runner.CLI.parent))
    import baseline
    import changes
    import comparison
    import read_codebase
    import snapshot_store
    import structure

    elapsed, counts = Counter(), Counter()
    nested = []

    def measure(label, original):
        @wraps(original)
        def timed(*args, **kwargs):
            counts[label] += 1
            nested.append(0)
            start = perf_counter_ns()
            try:
                return original(*args, **kwargs)
            finally:
                duration = perf_counter_ns() - start
                elapsed[label] += duration - nested.pop()
                if nested:
                    nested[-1] += duration
        return timed

    targets = [
        (baseline, "capture", "inventory"),
        (structure.Structure, "inspect", "syntax"),
        (structure.Structure, "finish", "resolve"),
        (baseline, "prepare_update", "prepare_cache"),
        (changes, "summarize", "compare"),
        (comparison, "graph_changes", "compare"),
        (snapshot_store, "stage_syntax", "stage_cache"),
        (snapshot_store, "publish", "publish"),
        (snapshot_store, "validate_graph", "validate"),
        (snapshot_store, "load_manifest", "load_version"),
    ]
    argv = ["--root", str(root), "--output", str(output), "--request", "/" + action, "--format", "markdown"]
    if action == "read":
        argv += ["--profile", "structural"]
    if size == 10000:
        import inventory
        targets += [(inventory, "read_bytes", "file_read"),
                    (inventory, "check_identity", "path_check")]
    with ExitStack() as stack:
        for owner, name, label in targets:
            stack.enter_context(patch.object(owner, name, measure(label, getattr(owner, name))))
        start = perf_counter_ns()
        status = read_codebase.main(argv)
        total = perf_counter_ns() - start
    runner.require_equal(status, 0, "diagnostic CLI failed")
    runner.require_equal(counts["inventory"], 2, "unexpected scan count")
    runner.require_equal(counts["syntax"], size, "unexpected inspection count")
    elapsed["other"] = total - sum(elapsed.values())
    if elapsed["other"] < 0:
        raise AssertionError("overlapping stage timings")
    print(json.dumps(dict(main_ms=round(total / 1e6, 3),
                          exclusive_ms={k: round(v / 1e6, 3) for k, v in elapsed.items()},
                          calls=counts)), file=sys.stderr)


def run(size=1000):
    from subprocess import run as launch
    rows = []
    with TemporaryDirectory(dir=ROOT, prefix="p72-profile-") as tmp:
        base = Path(tmp)
        root, output = base / "source", base / "data"
        meta = fixture.generate(root, fixture.Spec(size, "shared", 71, "typescript"))
        for seq, case in enumerate(("cold", "noop", "leaf"), 1):
            if case == "leaf":
                path = root / meta["leaf"]
                path.write_bytes(path.read_bytes().replace(b"return ", b"return 1 + "))
            before = runner.fingerprint(root)
            action = "read" if seq == 1 else "update"
            proc = launch([sys.executable, "-I", "-B", __file__, str(root), str(output), action, str(size)],
                          cwd=root, capture_output=True, check=True, timeout=900)
            runner.require_equal(runner.fingerprint(root), before, "input changed during profile")
            info = json.loads(proc.stderr)
            _, record, _ = runner.inspect(output, f"S{seq:03d}")
            parsed = record["metrics"]["parsed"]
            runner.validate_mode(case, size, record["actual"], parsed, record["metrics"]["reused"], record["reason"])
            rows.append(dict(case=case, parsed=parsed, **info))
    print(json.dumps(dict(fixture=meta, results=rows), sort_keys=True, indent=2))


if __name__ == "__main__":
    if len(sys.argv) == 1:
        run()
    elif len(sys.argv) == 2 and sys.argv[1] in ("1000", "10000"):
        run(int(sys.argv[1]))
    elif len(sys.argv) == 5 and sys.argv[3] in ("read", "update") and sys.argv[4] in ("1000", "10000"):
        profile(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], int(sys.argv[4]))
    else:
        raise SystemExit("Run with an optional size of 1000 or 10000.")
