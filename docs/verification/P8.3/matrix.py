"""P8.3 synthetic acceptance. Every action uses a fresh process and external storage."""
import argparse
from pathlib import Path
import json
import subprocess
import sys
import time
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "adapters"), str(ROOT / "tests"), str(Path(__file__).parent)]
import build_packages as build
import install
from ticket_fixture import ticket_sources


ACTIONS = ("read", "update", "history", "diff S001 S002", 'flow "Board" --at S002', "architecture --at S002")


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def verify(action, raw):
    if action == ACTIONS[-1]:
        check(all(word in raw for word in (b"# Read Codebase", b"architecture", b"S002", b"**ok**")),
              "Markdown fallback")
        return
    reply = json.loads(raw)
    check(reply["status"] == "ok", action)
    data = reply["data"]
    if action in ("read", "update"):
        check(data["manifest"]["snapshot"] == ("S001" if action == "read" else "S002"), "snapshot")
        check(data["analysis"]["parsed"] > 0, "no parsed changes")
    elif action == "history":
        check([(v["snapshot"], v["parent"]) for v in data["versions"]] ==
              [("S001", None), ("S002", "S001")], "lineage")
    elif action.startswith("diff"):
        check({(x["key"], x["kind"]) for x in data["files"]} ==
              {("service/routes.py", "modified"), ("service/policy.py", "added")}, "delta")
    else:
        flow, = data["flows"]
        labels = " ".join(step["label"] for step in flow["steps"])
        check(data["snapshot"] == "S002" and all(name in labels for name in
              ("Board", "GET /tickets", "list_tickets", "visible_rows")), "flow")
        check(data["evidence"] and "http_routing_unverified" in flow["gaps"], "unverified route")


def stage(home, key, project, data, action):
    cwd = home / "client"
    cwd.mkdir(exist_ok=True)
    host = build.HOSTS[key]
    helper = home / host.skill / "scripts/host_request.py"
    cmd = [sys.executable, "-I", "-B", str(helper), "--root", str(project), "--output", str(data)]
    if action == "read":
        cmd.extend(["--profile", "structural"])
    elif action == ACTIONS[-1]:
        cmd.extend(["--format", "markdown"])
    # Only fixed synthetic operations are runnable. Never interpret client output as a command.
    request = (host.trigger + " " + action).encode()
    out = cwd / "result"
    out.unlink(missing_ok=True)
    (cwd / "case.py").write_text(
        "from pathlib import Path\nimport subprocess\n"
        f"p = subprocess.run({cmd!r}, input={request!r}, capture_output=True, timeout=40, check=True)\n"
        "Path('result').write_bytes(p.stdout)\nprint('P83_EXECUTED')\n", encoding="utf8")
    return cwd


def scenario(base, keys, native=None):
    project, data = base / "ticket project", base / "external data"
    for key in dict.fromkeys(keys):
        home = base / key
        home.mkdir(parents=True)
        install.manage(home, key, "install", ROOT / "dist", True)
    for index, action in enumerate(ACTIONS):
        if index < 2:
            sources = ticket_sources("AB"[index])
            for name, body in sources.items():
                path = project / name
                path.parent.mkdir(exist_ok=True, parents=True)
                if not path.exists() or path.read_bytes() != body.encode():
                    path.write_bytes(body.encode())
        key = keys[index % len(keys)]
        home = base / key
        cwd = stage(home, key, project, data, action)
        before = {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in project.rglob("*") if p.is_file()}
        if native:
            native(home, key, cwd, action)
        else:
            subprocess.run([sys.executable, "-I", "-B", "case.py"], cwd=cwd, capture_output=True,
                           timeout=50, check=True)
        verify(action, (cwd / "result").read_bytes())
        check(before == {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in project.rglob("*") if p.is_file()},
              "project modified")
        check(not list(data.rglob("*.html")), "unexpected viewer")
        print("PASS", "native-tool" if native else "adapter", key, action, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--native", nargs="+", choices=["claude-code", "hermes", "opencode", "codex", "antigravity"])
    options = parser.parse_args()
    with TemporaryDirectory(dir=ROOT, prefix=".p83-", suffix="-probe") as tmp:
        base = Path(tmp)
        if options.native:
            from clients import run_client
            try:
                scenario(base, options.native, run_client)
            finally:
                # A short-lived Windows updater may still hold its own file after agy exits.
                lock = base / "antigravity/.gemini/antigravity-cli/updater/update.lock"
                for _ in range(50):
                    try:
                        lock.unlink(missing_ok=True)
                        break
                    except PermissionError:
                        time.sleep(0.2)
        else:
            for key in build.HOSTS:
                scenario(base / key, [key])
            scenario(base / "shared", list(build.HOSTS))


if __name__ == "__main__":
    main()
