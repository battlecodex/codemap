"""Read-only version queries. Never scan source files or load the active syntax cache."""
import baseline
import comparison
import git_metadata
import snapshot_store as store


MESSAGES = {
    **baseline.MESSAGES,
    "PROJECT_MISMATCH": "This snapshot belongs to a different project.",
    "SNAPSHOT_NOT_FOUND": "The requested snapshot does not exist in this project.",
    "INCOMPATIBLE_SNAPSHOT": "No comparable paths remain across the two scopes.",
    "LIMITED_COMPARISON": "Analysis profiles differ. Check reasons and limits before interpreting changes.",
    "GRAPH_UNAVAILABLE": "The comparison viewer requires two structural snapshots.",
    "EXPORT_EXISTS": "The viewer destination already exists. Existing files were preserved.",
    "EXPORT_FAILED": "Could not save the viewer. Check for incomplete output.",
}


def versions(db, project):
    if db is None:
        return []
    rows, heads = [], {}
    for (snapshot,) in db.execute("SELECT id FROM snapshots ORDER BY seq"):
        _, meta, run = store.checked_record(db, snapshot)
        if meta["project"] != project:
            raise store.StoreError("PROJECT_MISMATCH")
        lane = meta["lane"]
        parent = heads.get(lane)
        store.require(meta["parent"] == (parent["snapshot"] if parent else None))
        heads[lane] = meta
        # Older writers omitted summaries. Compare hashes without loading historical graphs.
        if not parent:
            summary = "baseline"
        elif meta["config_hash"] != parent["config_hash"]:
            summary = "profile_changed"
        else:
            summary = "unchanged" if meta["manifest_hash"] == parent["manifest_hash"] else "changed"
        stats = run.get("comparison", {})
        rows.append(dict(snapshot=snapshot, parent=meta["parent"], lane=lane, utc=run["utc"],
                         run=run["run"], requested=run["requested"], actual=run["actual"],
                         reason=run["reason"], coverage=meta["coverage"], profile=stats.get("profile"),
                         summary=summary, changes=stats.get("changes"), architecture=stats.get("architecture")))
    store.require({k: v["snapshot"] for k, v in heads.items()} ==
                  dict(db.execute("SELECT lane,snapshot FROM active")))
    return rows


def selected(db, project, snapshot):
    if db is None or not db.execute("SELECT 1 FROM snapshots WHERE id=?", (snapshot,)).fetchone():
        raise store.StoreError("SNAPSHOT_NOT_FOUND")
    manifest = store.load_manifest(db, snapshot, include_graph=True)
    if manifest["project"] != project:
        raise store.StoreError("PROJECT_MISMATCH")
    store.validate_graph(manifest["graph"], manifest["files"])
    return manifest


def execute(action, root, output, ids, *, save_viewer=False):
    status, diagnostics = "ok", []
    try:
        project = store.project_id(root)
        lane, _ = git_metadata.current(root)
        with store.readonly(root, output, project) as db:
            active = store.pointer(db, lane) if db is not None else None
            data = dict(project=project, lane=lane, active=active)
            if action == "history":
                data["versions"] = versions(db, project)
            else:
                first = selected(db, project, ids[0])
                if action == "show":
                    graph = first.pop("graph")
                    data.update(manifest=first, graph=graph)
                else:
                    second = first if ids[1] == ids[0] else selected(db, project, ids[1])
        # Release the reader before computing potentially large endpoint comparisons.
        if action == "diff":
            if save_viewer and any(m["profile"]["depth"] not in ("structural", "deep") for m in (first, second)):
                raise store.StoreError("GRAPH_UNAVAILABLE")
            data.update(comparison.compare(first, second))
            if save_viewer:
                import viewer
                data["viewer"] = viewer.save(root, output, first, second, data)
            if data["compatibility"] == "limited":
                status = "partial"
                diagnostics.append(dict(code="LIMITED_COMPARISON", message=MESSAGES["LIMITED_COMPARISON"]))
    except baseline.INDEX_ERRORS as exc:
        code = baseline.error_code(exc)
        status, data = "error", None
        diagnostics = [dict(code=code, message=MESSAGES[code])]
    return dict(schema=1, operation=action, status=status, data=data, diagnostics=diagnostics)
