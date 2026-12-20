"""Build a stable inventory baseline without reading source from a previous run."""
from datetime import datetime, timezone
import errno
import os
from pathlib import Path
import sqlite3
import sys
from time import monotonic
from uuid import uuid4

import changes
import comparison
import git_metadata
import inventory
import snapshot_store as store

EMPTY_GRAPH = dict(nodes=[], edges=[], evidence=[], unresolved=[])
MESSAGES = {
    "PARSE_ERROR": "Invalid syntax. Check the listed files and lines. No snapshot was published.",
    "PARSER_LIMIT": "The source exceeds parser limits. No snapshot was published.",
    "PARSER_UNAVAILABLE": "Check requirements-structural.txt in the skill environment. No snapshot was published.",
    "INPUT_UNSTABLE": "Inputs or Git identity changed during capture or publication. No snapshot was published.",
    "INCOMPLETE_INVENTORY": "Some inputs could not be verified. No snapshot was published.",
    "INVENTORY_UNAVAILABLE": "Cannot safely inventory this project.",
    "BUSY": "The index is locked or the active snapshot changed. Check status before retrying.",
    "NO_BASELINE": "No existing index to recover. Select the original data directory.",
    "RECOVERY_REQUIRED": "SQLite needs a writable rollback. Use --recover with the same root and output.",
    "INDEX_CORRUPT": "Index identity or snapshot integrity check failed.",
    "UNSUPPORTED_SCHEMA": "This snapshot schema is unsupported.",
    "UNSAFE_OUTPUT": "Choose an external directory without links to project data.",
    "STORAGE_ERROR": "Unable to complete the index operation in the selected data directory.",
    "STORAGE_FULL": "Storage or database size limit reached. Check available space and status before retrying.",
}


def capture(root, analyzer=None):
    rules, exclusions = [], []
    result = inventory.scan(root, fingerprints=rules, exclusions=exclusions,
                            inspect_source=analyzer.inspect if analyzer else None)
    if result["status"] != "ok":
        return result, None
    profile = dict(parser="inventory-1", resolver="none", depth="inventory",
                   python=list(sys.version_info[:3]), scope=dict(
                       policy="builtins-1", max_bytes=inventory.MAX_BYTES,
                       max_ignore_bytes=inventory.MAX_IGNORE_BYTES,
                       ignore_case=os.name == "nt", rules_hash=store.digest(sorted(rules))))
    if exclusions:
        profile["scope"]["exclusions_hash"] = store.digest(sorted(exclusions))
    return result, profile


def failure(code, run=None, data=None):
    partial = code in {"INCOMPLETE_INVENTORY", "PARSE_ERROR", "PARSER_LIMIT", "PARSER_UNAVAILABLE"}
    status = "partial" if partial else "error"
    payload = None
    if run:
        # A comparison prepared for publication is not a committed result.
        run.pop("comparison", None)
        run.update(status=status, reason=code)
        payload = {"run": run}
        if data is not None:
            payload.update(coverage=data["coverage"], issues=data["issues"])
            if "analysis" in data:
                payload["analysis"] = data["analysis"]
    return dict(schema=1, operation=run["requested"] if run else "baseline", status=status, data=payload,
                diagnostics=[dict(code=code, message=MESSAGES[code])])


def error_code(exc):
    if isinstance(exc, store.StoreError):
        return exc.args[0]
    if isinstance(exc, OSError) and (exc.errno == errno.ENOSPC or getattr(exc, "winerror", None) in (39, 112)):
        return "STORAGE_FULL"
    if isinstance(exc, sqlite3.Error):
        if getattr(exc, "sqlite_errorcode", 0) == sqlite3.SQLITE_READONLY_ROLLBACK:
            return "RECOVERY_REQUIRED"
        value = getattr(exc, "sqlite_errorcode", 0) & 255
        if value == sqlite3.SQLITE_FULL:
            return "STORAGE_FULL"
        if value in (sqlite3.SQLITE_LOCKED, sqlite3.SQLITE_BUSY):
            return "BUSY"
        if value in (sqlite3.SQLITE_CORRUPT, sqlite3.SQLITE_NOTADB, sqlite3.SQLITE_ERROR):
            return "INDEX_CORRUPT"
    if isinstance(exc, (TypeError, ValueError, KeyError, IndexError, AttributeError)):
        return "INDEX_CORRUPT"
    return "STORAGE_ERROR"


def prepare_update(db, previous, profile, files, analyzer):
    if analyzer:
        from structure import ParseFailure
        try:
            analyzer.prepare(files)
        except ParseFailure:
            # Let the verification pass report parser errors with source paths.
            return "full", "PROFILE_CHANGED"
        profile = analyzer.profile(profile, files)
    reason = changes.fallback(previous, profile)
    if reason:
        return "full", reason
    if analyzer:
        cache = store.load_syntax(db, previous)
        if cache is None:
            return "full", "CACHE_INVALID"
        analyzer.cache = cache
    return ("reuse" if previous["files"] == files else "incremental"), None


def build(db, root, output, run, git, structural=False):
    start = monotonic()
    updating = run["requested"] == "update"
    deep = run["requested"] == "deep"
    if deep:
        structural = True
    previous = None
    if run["base"] and run["requested"] in ("read", "update", "deep"):
        previous = store.load_manifest(db, run["base"], include_graph=structural is not False)
        if updating and structural is None:
            # Resolve the effective profile under the same writer lock as the scan.
            depth = previous["profile"]["depth"]
            store.require(depth in ("inventory", "structural", "deep"))
            deep = depth == "deep"
            structural = deep or depth == "structural"
        if structural:
            store.validate_graph(previous["graph"], previous["files"])
    for _ in range(2):
        analyzer = None
        run.update(actual="full", reason=None)
        first = capture(root)
        if first[0]["status"] != "ok":
            result, profile = first
            break
        # Only parse during the verification pass. Discard an unstable pass in full.
        if structural:
            from structure import Structure
            analyzer = Structure(deep=deep)
        if updating:
            run["actual"], run["reason"] = prepare_update(
                db, previous, first[1], first[0]["data"]["files"], analyzer)
        result, profile = capture(root, analyzer) if analyzer else capture(root)
        if result["status"] != "ok":
            break
        if first == (result, profile) and git_metadata.current(root) == (run["lane"], git):
            break
    else:
        raise store.StoreError("INPUT_UNSTABLE")

    data = result["data"]
    run["metrics"]["ms"] = round((monotonic() - start) * 1000)
    if data:
        run["metrics"]["parsed"] = data["coverage"]["parsed"]
    if result["status"] != "ok":
        return failure(result["diagnostics"][0]["code"], run, data)

    graph = EMPTY_GRAPH
    if analyzer:
        profile = analyzer.profile(profile, data["files"])
        data["analysis"] = analyzer.summary()
        run["metrics"].update(parsed=analyzer.parsed - analyzer.reused, reused=analyzer.reused)
        if analyzer.errors:
            return failure(data["analysis"]["errors"][0]["code"], run, data)
        graph = analyzer.finish()
    elif updating and previous and run["actual"] != "full":
        prior = {f["path"]: f["hash"] for f in previous["files"]}
        reused = sum(prior.get(f["path"]) == f["hash"] for f in data["files"])
        run["metrics"].update(parsed=len(data["files"]) - reused, reused=reused)
    manifest = dict(schema=1, project=run["project"], lane=run["lane"], parent=run["base"],
                    run=run["run"], git=git, profile=profile, config_hash=store.digest(profile),
                    files=data["files"], manifest_hash=store.digest(data["files"]),
                    graph_hash=store.digest(graph), coverage=data["coverage"])

    def validate():
        store.safe_store(root, output, run["project"])
        # The branch can change after the verification pass, even while
        # graph objects are staged. The last check runs inside the commit boundary.
        if git_metadata.current(root) != (run["lane"], git):
            raise store.StoreError("INPUT_UNSTABLE")

    traces = {}
    if deep:
        from flow import overview
        traces = overview(profile, graph, data["files"])
    summary, counts, delta, architecture = "inventory_only", None, None, None
    if run["requested"] in ("read", "update", "deep"):
        summary, counts, delta = changes.summarize(previous, manifest, graph)
        if analyzer and delta is not None:
            architecture, _, _ = comparison.graph_changes(previous["graph"], graph)
    run["comparison"] = dict(profile=profile["depth"], summary=summary, changes=counts,
                             architecture=architecture)
    run["metrics"]["ms"] = round((monotonic() - start) * 1000)
    validate()
    store.stage_syntax(db, manifest, analyzer.syntax if analyzer else None)
    completed, saved = store.publish(db, run, manifest, graph, validate)
    payload = dict(run=completed, manifest=saved, coverage=data["coverage"], summary=summary, changes=counts,
                   languages=data["languages"], stack=data["stack"], pruned=data["pruned"])
    if run["requested"] in ("read", "update", "deep"):
        payload.update(delta=delta, comparison_reason=changes.fallback(previous, profile),
                       architecture=architecture)
    if analyzer:
        payload.update(analysis=data["analysis"], graph=graph, **traces)
    return dict(schema=1, operation=run["requested"], status="ok", diagnostics=[], data=payload)


def new_run(project, lane, active, requested):
    return dict(schema=1, project=project, lane=lane, run="R-" + uuid4().hex,
                utc=datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
                tool="read-codebase-p3.5", requested=requested,
                actual="preview" if requested == "quick" else "full",
                base=active, snapshot=None, active=active, reason=None,
                metrics=dict(ms=0, parsed=0))


INDEX_ERRORS = (store.StoreError, sqlite3.Error, OSError, RuntimeError, TypeError, ValueError,
                KeyError, IndexError, AttributeError)


def recover(root, output):
    try:
        project = store.project_id(root)
        lane, _ = git_metadata.current(root)
        data = store.recover(root, output, project, lane)
        return dict(schema=1, operation="recover", status="ok", data=data, diagnostics=[])
    except INDEX_ERRORS as exc:
        return dict(failure(error_code(exc)), operation="recover")


def create(root, output, *, requested="baseline", structural=False):
    run = None
    try:
        root = Path(root).resolve(strict=True)
        output = Path(output).absolute()
        project = store.project_id(root)
        lane, git = git_metadata.current(root)
        with store.connect(root, output, project) as db:
            active = store.pointer(db, lane)
            last = store.latest_run(db, project, lane)
            store.require((last["active"] if last else None) == active)
            run = new_run(project, lane, active, requested)
            try:
                result = build(db, root, output, run, git, structural)
            except INDEX_ERRORS as exc:
                result = failure(error_code(exc), run)
            if result["status"] != "ok":
                try:
                    db.rollback()
                    store.safe_store(root, output, project)
                    with db:
                        db.execute("BEGIN IMMEDIATE")
                        run["active"] = store.pointer(db, lane)
                        store.save_run(db, run)
                except INDEX_ERRORS:
                    result["diagnostics"].append(dict(code="RUN_NOT_SAVED",
                                                      message="Could not record failed attempt."))
            return result
    except INDEX_ERRORS as exc:
        return dict(failure(error_code(exc), run), operation=requested)
