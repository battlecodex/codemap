"""Run a private read-only pilot. All artifacts and even the counts are local only."""
import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import sys
from urllib.parse import urlsplit
from urllib.request import url2pathname
import warnings

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "skills/read-codebase/scripts"))
import baseline
import git_metadata
import read_codebase as cli
import reports
import snapshot_store as store


class Failed(Exception):
    """Only fixed internal reason codes may reach the console."""


def require(condition, code):
    if not condition:
        raise Failed(code)


def guard(root, output, blocked):
    def deny(reason):
        blocked.append(reason)
        raise PermissionError(reason)

    def audit(event, args):
        if event.startswith("socket.") or event in {"subprocess.Popen", "os.system", "os.exec",
                                                   "os.spawn", "os.startfile", "os.link", "os.symlink"}:
            deny("NETWORK_OR_EXECUTION")
        if event == "exec":
            name = args[0].co_filename
            if not name.startswith("<") and Path(name).absolute().is_relative_to(root):
                deny("TARGET_CODE")
            return
        if event == "open":
            if not args[2] & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_APPEND | os.O_TRUNC):
                return
        elif event not in {"os.remove", "os.mkdir", "os.rmdir", "os.rename", "os.truncate",
                           "os.chmod", "os.utime", "sqlite3.connect"}:
            return
        for value in args[:2 if event == "os.rename" else 1]:
            if not isinstance(value, (str, bytes)):
                deny("UNKNOWN_DESTINATION")
            raw = os.fsdecode(value)
            if event == "sqlite3.connect" and raw.startswith("file:"):
                uri = urlsplit(raw)
                if uri.netloc:
                    deny("NETWORK_DATABASE")
                raw = url2pathname(uri.path)
            path = Path(raw).resolve()
            if not path.is_relative_to(output) or path.is_relative_to(root):
                deny("OUTSIDE_OUTPUT")

    sys.addaudithook(audit)


def fingerprint(root):
    capture, profile = baseline.capture(root)
    require(capture["status"] == "ok", "INCOMPLETE_INVENTORY")
    files = capture["data"]["files"]
    times = [(root / item["path"]).lstat().st_mtime_ns for item in files]
    return store.digest(files), store.digest(profile), times, git_metadata.current(root)


def run(root, output, summary):
    require(root.is_dir() and not output.is_relative_to(root) and not root.is_relative_to(output),
            "UNSAFE_OUTPUT")
    require(output.parent.is_dir() and not os.path.lexists(output), "OUTPUT_NOT_NEW")
    blocked = []
    guard(root, output, blocked)
    before = fingerprint(root)
    output.mkdir(mode=0o700)

    def request(action, *args):
        summary["step"] = action.split()[0]
        options = cli.options(["--root", str(root), "--output", str(output),
                               "--request", "/read-codebase " + action, *args])
        result = cli.dispatch(options)
        codes = [d["code"] for d in result["diagnostics"]]
        if result["status"] != "ok":
            if action.startswith(("verify", "index")) and codes == ["CONFLICTS_FOUND"]:
                summary["review_needed"] = True
            else:
                raise Failed(codes[0] if codes else "REQUEST_FAILED")
        return result

    try:
        initial = request("deep", "--save-reports")["data"]
        first = initial["manifest"]
        require(first["snapshot"] == "S001" and first["manifest_hash"] == before[0], "BASELINE_DRIFT")
        graph = initial["graph"]
        summary.update(files=len(first["files"]), parsed=initial["run"]["metrics"]["parsed"],
                       nodes=len(graph["nodes"]), edges=len(graph["edges"]),
                       unresolved=len(graph["unresolved"]), flows=len(initial["flows"]))
        del initial, graph
        updated = request("update")["data"]
        current = updated["manifest"]
        summary.update(reparsed=updated["run"]["metrics"]["parsed"],
                       same_graph=current["graph_hash"] == first["graph_hash"])
        require(current["snapshot"] == "S002" and current["parent"] == "S001", "WRONG_PARENT")
        require(updated["run"]["actual"] == "reuse" and summary["reparsed"] == 0 and summary["same_graph"]
                and all(current[k] == first[k] for k in ("manifest_hash", "config_hash")), "REUSE_FAILED")
        del updated
        request("diff S001 S002")
        verified = request("verify --at S002")["data"]
        require(verified["integrity"] == "ok" and verified["freshness"] == "current"
                and verified["stale_evidence"] == 0 and not verified["scope_changed"], "VERIFY_FAILED")
        summary.update(freshness=verified["freshness"], integrity=verified["integrity"],
                       conflicts=len(verified["conflicts"]), truncated=verified["truncated"])
        index = request("index --at S002")["data"]
        summary["reusable"] = index["reusable"]
        require(request("graph export --at S002", "--save-graph")["data"]["graph_hash"]
                == first["graph_hash"], "EXPORT_DRIFT")
        project = output / current["project"]
        for action in ("architecture", "layers"):
            response = request(action + " --at S002", *(["--save-viewer"] if action == "architecture" else []))
            with (output / (action + ".md")).open("x", encoding="utf8") as report:
                report.write(reports.markdown(response))
        require(request("status")["data"]["active"] == "S002", "ACTIVE_DRIFT")
        with closing(sqlite3.connect((project / "index.sqlite").as_uri() + "?mode=ro", uri=True)) as db:
            require(db.execute("PRAGMA integrity_check").fetchone() == ("ok",), "SQLITE_INTEGRITY")
            require(db.execute("SELECT count(*) FROM objects").fetchone() == (3,), "DUPLICATE_PAYLOAD")
        for name in ("reports/S001/INDEX.md", "reports/S001/report.json",
                     "exports/S002/graph.json", "reports/S002/graph.html"):
            require((project / name).stat().st_size > 0, "EMPTY_ARTIFACT")
        summary["step"] = "complete"
    finally:
        summary["unchanged"] = before == fingerprint(root)
        summary["blocked"] = len(blocked)
        require(not blocked and summary["unchanged"], "AUDIT_FAILED")


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--root", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    summary = {"step": "preflight"}
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            root = cli.local_path(args.root).resolve(strict=True)
            output = cli.local_path(args.output)
            require(output == output.resolve(), "UNSAFE_OUTPUT")
            run(root, output, summary)
    except Failed as exc:
        summary["problem"] = str(exc)
    except Exception as exc:
        # Tracebacks and exception text can include private paths or source fragments.
        summary["problem"] = type(exc).__name__
    print(json.dumps(summary, sort_keys=True))
    return int("problem" in summary)


if __name__ == "__main__":
    sys.exit(main())
