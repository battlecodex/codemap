"""Run the published CLI examples against a clean copy and synthetic data only."""
import json
import os
from pathlib import Path
import platform
import shlex
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "adapters"))
import build_packages as build

CLI = "skills/read-codebase/scripts/read_codebase.py"


def require(condition, label):
    if not condition:
        raise AssertionError(label)


def test(base):
    checkout = base / "fresh copy"
    files = ["README.md", "examples/quickstart.py", "adapters/build_packages.py", "adapters/install.py",
             "adapters/host_request.py", "adapters/opencode.md", "skills/read-codebase/agents/openai.yaml"]
    files.extend(build.PACKAGE_DOCS)
    files.extend("skills/read-codebase/" + name for name in build.CORE)
    for name in files:
        target = checkout / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(build.read_file(ROOT, name))

    paths = {"<project>": base / "shop Ω", "<data>": base / "private store",
             "<packages>": base / "packages", "<profile>": base / "profile"}
    project, data = paths["<project>"], paths["<data>"]
    project.mkdir()
    paths["<profile>"].mkdir()
    env = os.environ.copy()
    env.update(TMP=str(base), TEMP=str(base), TMPDIR=str(base), READ_CODEBASE_HOME=str(base / "unused"))
    readme = (checkout / "README.md").read_text(encoding="utf8")
    lines = [shlex.split(line) for line in readme.splitlines() if line.startswith("python -I -B ")]
    require("[@BattleCodex](https://github.com/BattleCodex)" in readme, "missing project credit")

    def run(*args, documented=True):
        # Only execute fixed argument vectors. Markdown is checked as data.
        if documented:
            require(["python", "-I", "-B", *args] in lines, "README command missing " + args[0])
        cmd = [sys.executable, "-I", "-B", "-S", *(str(paths.get(x, x)) for x in args)]
        proc = subprocess.run(cmd, cwd=checkout, env=env, capture_output=True, timeout=60)
        require(proc.returncode == 0 and not proc.stderr, f"{args[0]} exit {proc.returncode}")
        return proc.stdout.decode("utf8")

    demo = run("examples/quickstart.py")
    demo_root, = base.glob("read-codebase-demo-*")
    viewer, = demo_root.glob("data/*/reports/S001-S002/graph.html")
    require(viewer.as_uri() in demo and "S001" in demo and "S002" in demo, "viewer path")
    require("discount" in viewer.read_text(encoding="utf8"), "missing new symbol")
    require(len(list(demo_root.glob("data/*/reports/*/INDEX.md"))) == 2, "reports")
    print("PASS quickstart without site packages, S001 and S002 reports and offline viewer")

    common = [CLI, "--root", "<project>", "--output", "<data>"]

    def markdown(action, *flags):
        result = run(*common, "--request", "/read-codebase " + action, *flags, "--format", "markdown")
        require(("· INDEX ·" if "--save-reports" in flags else "**ok**") in result, action)
        return result

    item = project / "cart.py"
    item.write_bytes(b"def count(items): return len(items)\n")
    markdown("quick")
    require(not data.exists(), "quick persisted data")
    require("S001" in markdown("read", "--profile", "structural", "--save-reports"), "first read")
    item.write_bytes(b"def count(items): return len(items)\ndef empty(items): return count(items) == 0\n")
    before = item.read_bytes(), item.stat().st_mtime_ns
    require("S002" in markdown("update"), "update")
    history = markdown("history")
    require("S001" in history and "S002" in history, "history")
    markdown("diff S001 S002", "--save-viewer")
    status = json.loads(run(*common, "--request", "/read-codebase status"))["data"]
    folder = data / status["project"]
    require(status["active"] == "S002" and (folder / "reports/S001-S002/graph.html").is_file(), "status")
    recovered = json.loads(run(*common, "--recover"))["data"]
    require(recovered["checked_snapshots"] == 2 and recovered["active"] == "S002", "recovery")
    require(not (base / "unused").exists(), "wrong output")
    require((item.read_bytes(), item.stat().st_mtime_ns) == before and list(project.iterdir()) == [item],
            "project changed")
    print("PASS quick, structural read, update, history, diff, status, recovery and output isolation")

    run("adapters/build_packages.py", "--output", "<packages>")
    flags = ["--host", "codex", "--home", "<profile>"]
    setup = ["adapters/install.py", "install", *flags, "--dist", "<packages>"]
    require(not json.loads(run(*setup))["changed"] and not list(paths["<profile>"].iterdir()), "preview")
    require(json.loads(run(*setup, "--apply", documented=False))["changed"], "apply")
    wrapper = paths["<profile>"] / build.HOSTS["codex"].skill / "scripts/host_request.py"
    result = subprocess.run([sys.executable, "-I", "-B", "-S", str(wrapper), "--root", str(project),
                             "--output", str(data)], cwd=checkout, input=b"$read-codebase history",
                            env=env, capture_output=True, check=True, timeout=60)
    require(json.loads(result.stdout)["data"]["active"] == "S002", "adapter history")
    run("adapters/install.py", "uninstall", *flags, "--apply", documented=False)
    require(not wrapper.exists() and markdown("history") == history, "uninstall history")
    require(sorted(p.relative_to(checkout).as_posix() for p in checkout.rglob("*") if p.is_file()) == sorted(files),
            "checkout changed")
    print("PASS package build, Codex preview, staged install, adapter history and uninstall")


if __name__ == "__main__":
    print(platform.system(), platform.python_version(), flush=True)
    with TemporaryDirectory(dir=ROOT, prefix="P91 test ") as tmp:
        test(Path(tmp).resolve())
