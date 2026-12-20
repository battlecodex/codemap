"""Self-contained offline HTML. Only package assets can supply executable content."""
from base64 import b64encode
from hashlib import sha256
import json
from pathlib import Path

from inventory import link
import snapshot_store as store


def snapshot(manifest):
    return {key: manifest[key] for key in ("project", "snapshot", "lane", "profile", "graph_hash", "graph")}


def module_changes(first, second, diff):
    """Project P3 structural changes onto files and directed pairs, excluding evidence-only shifts."""
    delta = {k: diff[k] for k in ("compatibility", "reasons", "files")}
    if diff["structure"] is None:
        return dict(delta, modules=None, links=None, evidence_changes=None)

    def pairs(manifest):
        graph = manifest["graph"]
        paths = {n["id"]: n["module"] for n in graph["nodes"]}
        return {(paths[e["source"]], paths[e["target"]]) for e in graph["edges"]
                if e["kind"] != "declares"}

    modules, changed = {}, set()
    for item in diff["structure"]:
        fact = item["after"] or item["before"]
        if item["entity"] == "nodes":
            if fact["kind"] == "module":
                modules[fact["module"]] = item["kind"]
            else:
                modules.setdefault(fact["module"], "modified")
        else:
            src, dst = item["source_module"], item["target_module"]
            modules.setdefault(src, "modified")
            if src != dst and fact["kind"] != "declares":
                changed.add((src, dst))
    left, right = pairs(first), pairs(second)
    links = [[src, dst, "added" if (src, dst) not in left else
              "removed" if (src, dst) not in right else "modified"] for src, dst in sorted(changed)]
    return dict(delta, modules=modules, links=links, evidence_changes=len(diff["evidence_changes"]))


def document(manifest, second=None, diff=None):
    assets = Path(__file__).resolve().parents[1] / "assets"
    html = (assets / "viewer.html").read_text(encoding="utf-8")
    script = (assets / "viewer.js").read_text(encoding="utf-8")
    style = (assets / "viewer.css").read_text(encoding="utf-8")
    digest = b64encode(sha256(script.encode()).digest()).decode()
    payload = snapshot(manifest)
    if second is not None:
        payload = dict(versions=[payload, snapshot(second)], delta=module_changes(manifest, second, diff))
    # Inject untrusted JSON last, with no HTML delimiters even inside script data.
    data = json.dumps(payload, ensure_ascii=True, separators=(",", ":")).replace("<", "\\u003c")
    return (html.replace("@DIGEST@", digest).replace("@STYLE@", style)
            .replace("@SCRIPT@", script).replace("@DATA@", data)).encode("utf-8")


def save(root, output, manifest, second=None, diff=None):
    folder = store.safe_store(root, output, manifest["project"]).parent
    version = manifest["snapshot"]
    if second is not None:
        version += "-" + second["snapshot"]
    try:
        content = document(manifest, second, diff)
        for name in ("reports", version):
            folder /= name
            folder.mkdir(mode=0o700, exist_ok=True)
            if link(folder.lstat()) or folder.resolve(strict=True) != folder:
                raise store.StoreError("UNSAFE_OUTPUT")
        with (folder / "graph.html").open("xb") as stream:
            stream.write(content)
    except FileExistsError:
        raise store.StoreError("EXPORT_EXISTS") from None
    except (OSError, RuntimeError):
        raise store.StoreError("EXPORT_FAILED") from None
    return f"reports/{version}/graph.html"
