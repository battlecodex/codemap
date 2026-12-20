"""Run each unittest module in an isolated process. Print only bounded test summaries."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import platform
import re
import subprocess
import sys
from time import monotonic

ROOT = Path(__file__).resolve().parents[3]


def run(module):
    command = [sys.executable, "-I", "-B", "-m", "unittest", "discover", "-s", "tests", "-p", module, "-v"]
    try:
        proc = subprocess.run(command, cwd=ROOT, capture_output=True, timeout=900)
    except subprocess.TimeoutExpired:
        return module, 0, [], "timeout"
    lines = proc.stderr.decode("utf8", errors="replace")
    result = re.search(r"^Ran (\d+) tests? in ([0-9.]+)s\s+OK(?: \(skipped=(\d+)\))?\s*\Z", lines, re.M)
    skipped = re.findall(r"^(test_\w+) .*?\.\.\. skipped ", lines, re.M)
    if proc.returncode or not result or int(result[1]) == 0 or int(result[3] or 0) != len(skipped):
        return module, 0, [], "failed"
    return module, int(result[1]), skipped, result[2] + "s"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, choices=range(1, 9), default=3)
    opts = parser.parse_args()
    modules = sorted(p.name for p in (ROOT / "tests").glob("test_*.py"))
    if not modules or any(not re.fullmatch(r"test_\w+\.py", name) for name in modules):
        raise SystemExit("Invalid test inventory")
    if list((ROOT / "tests").glob("*/**/test_*.py")):
        raise SystemExit("Nested test discovery needs review")
    print(platform.system(), platform.machine(), platform.python_version(), "jobs", opts.jobs, flush=True)
    start = monotonic()
    total = skipped = failures = 0
    with ThreadPoolExecutor(opts.jobs) as pool:
        for name, count, skips, elapsed in pool.map(run, modules):
            total += count
            skipped += len(skips)
            failures += int(count == 0)
            print(name, count, elapsed, "skipped", len(skips), *skips, flush=True)
    print("modules", len(modules), "failed modules", failures, "passed", total - skipped,
          "skipped", skipped, "seconds", round(monotonic() - start, 2))
    if failures:
        raise SystemExit("Run failed modules individually for diagnostics")


if __name__ == "__main__":
    main()
