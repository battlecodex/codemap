"""Inventory-backed skill operations. Queries never initialize an index."""
import sqlite3
from time import monotonic

import baseline
import git_metadata
import inventory
import reports
import snapshot_store as store

LIMITATIONS = [
    "Inventory only. No AST, dependency graph or runtime analysis.",
    "Supported UTF-8 text up to the per-file limit. Ignore rules and safety exclusions apply.",
    "Frameworks are inferred from supported manifests, not runtime evidence.",
]


def status(root, output, project, lane):
    data = dict(project=project, lane=lane, active=None, health="empty", freshness="unchecked",
                last_run=None, last_status=None, last_ms=None, scope=None, coverage=None)
    with store.readonly(root, output, project) as db:
        if db is not None:
            active = store.pointer(db, lane)
            last = store.latest_run(db, project, lane)
            if last and last["active"] != active:
                raise store.StoreError("INDEX_CORRUPT")
            if last:
                data.update(last_run=last["run"], last_status=last["status"], last_ms=last["metrics"]["ms"])
                if last["status"] != "ok":
                    data["freshness"] = "unknown"
            if active:
                m = store.load_manifest(db, active)
                if not last or (m["project"], m["lane"]) != (project, lane):
                    raise store.StoreError("INDEX_CORRUPT")
                data.update(active=active, health="ok", scope=m["profile"]["scope"], profile=m["profile"]["depth"],
                            coverage=m["coverage"], manifest_hash=m["manifest_hash"])
    return dict(schema=1, operation="status", status="ok", data=data, diagnostics=[])


def quick(root, output, project, lane):
    with store.readonly(root, output, project) as db:
        active = store.pointer(db, lane) if db is not None else None
    run = baseline.new_run(project, lane, active, "quick")
    start = monotonic()
    result = inventory.scan(root, preview=True)
    data = result["data"]
    run["metrics"]["ms"] = round((monotonic() - start) * 1000)
    if data is None:
        return baseline.failure("INVENTORY_UNAVAILABLE", run)
    run["metrics"]["parsed"] = data["coverage"]["parsed"]
    run["status"] = result["status"]
    if result["diagnostics"]:
        run["reason"] = result["diagnostics"][0]["code"]
    data.update(run=run, summary="preview")
    result["operation"] = "quick"
    return result


def execute(action, root, output, save_reports=False, *, structural=False):
    if action in ("read", "update", "deep"):
        response = baseline.create(root, output, requested=action, structural=structural)
    else:
        try:
            project = store.project_id(root)
            lane, _ = git_metadata.current(root)
            response = (quick if action == "quick" else status)(root, output, project, lane)
        except (sqlite3.Error, store.StoreError, OSError, RuntimeError) as exc:
            return dict(baseline.failure(baseline.error_code(exc)), operation=action)
        except (TypeError, ValueError, KeyError, IndexError):
            return dict(baseline.failure("INDEX_CORRUPT"), operation=action)

    data = response["data"]
    if data is not None:
        if structural is None:
            structural = "analysis" in data
        data["limitations"] = list(LIMITATIONS)
        if structural or data.get("profile") in ("structural", "deep"):
            data["limitations"][0] = "Static analysis only. Local targets are inferred. Runtime behavior is unverified."
        if action == "status":
            data["limitations"].append("Health covers the active index only. Source freshness was not checked.")
        elif action == "quick":
            data["limitations"].append("Bounded preview only. No snapshot was created.")
        elif response["status"] == "ok":
            data["limitations"].append("A snapshot cannot restore source text." if structural else
                                       "The graph is empty. A snapshot cannot restore source text.")
        if "run" in data and "coverage" in data:
            data["max_bytes"] = inventory.MAX_BYTES
    if save_reports and action in ("read", "update", "deep") and response["status"] == "ok":
        try:
            reports.save(response, root, output)
        except (OSError, RuntimeError, store.StoreError):
            response["status"] = "partial"
            response["diagnostics"].append(dict(code="REPORT_NOT_SAVED", message=(
                "Snapshot committed. Export incomplete. Check the external reports directory.")))
    return response
