"""Build disposable browser cases from a private-free, synthetic snapshot store."""
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT = ROOT / ".p44-probe" / "cases"
sys.path[:0] = [str(ROOT / "skills/read-codebase/scripts"), str(ROOT / "tests")]
import baseline
import comparison
import graph_query
import history
import snapshot_store as store
import viewer
from test_operations import state


def dense(count):
    return {f"m{i:02}.py": "".join(f"import m{(i+j) % count:02}\n" for j in range(1, 13))
            + f"def run_{i:02}(): pass\n" for i in range(count)}


def write_case(base, name, first, second):
    root, output = base / "source", base / "data"
    root.mkdir()
    for index, files in enumerate((first, second)):
        for path in root.iterdir():
            if path.name not in files:
                path.unlink()
        for path, content in files.items():
            (root / path).write_bytes(content.encode())
        result = baseline.create(root, output, requested="update" if index else "read", structural=True)
        assert result["status"] == "ok", result["diagnostics"]
    # Deliberately reuse an old path and invalidate every current source before historical queries.
    for path in first.keys() | second.keys():
        (root / path).write_bytes(b"PRIVATE_SENTINEL(")
    before = state(root), state(output)
    versions = []
    for snapshot in ("S001", "S002"):
        response = history.execute("show", root, output, [snapshot])
        assert response["status"] == "ok"
        data = response["data"]
        versions.append(dict(data["manifest"], graph=data["graph"]))
    a, b = versions
    if name == "labels":
        # Windows disallows tag delimiters in paths. Exercise serialization and DOM sinks in memory.
        for doc in versions:
            replace_label(doc)
        diff = comparison.compare(a, b)
        single, pair = viewer.document(a), viewer.document(a, b, diff)
        assert before == (state(root), state(output))
    else:
        single_view = graph_query.execute(root, output, "S001", None, False, action="architecture", save_viewer=True)
        both = history.execute("diff", root, output, ["S001", "S002"], save_viewer=True)
        assert single_view["status"] == both["status"] == "ok"
        def content(response):
            data = response["data"]
            return (output / data["project"] / data["viewer"]).read_bytes()
        single, pair = content(single_view), content(both)
        assert before == (state(root), {k:v for k,v in state(output).items() if k.name != "graph.html"})
        for doc, sources in zip(versions, (first, second)):
            for proof in doc["graph"]["evidence"]:
                assert proof["hash"] == hashlib.sha256(sources[proof["path"]].encode()).hexdigest()
    for mode, content in (("single", single), ("pair", pair)):
        assert b"PRIVATE_SENTINEL" not in content
        data = content.split(b'id="snapshot">')[1].split(b'</script>')[0]
        assert b"<" not in data
        decoded = json.loads(data)
        embedded = decoded["versions"] if mode == "pair" else [decoded]
        assert embedded == [viewer.snapshot(doc) for doc in versions[:len(embedded)]]
        (OUT / f"{name}-{mode}.html").write_bytes(content.replace(a["project"].encode(), b"P-fixture"))
    print(name, "OK", len(first), "->", len(second), "modules,", len(single), len(pair), "bytes")


def replace_label(doc):
    bad = "Ω </script><img src='blocked.png'> & [text](file) " + "x" * 80
    doc["lane"] = bad
    graph = doc["graph"]
    for node in graph["nodes"]:
        if node["module"] == "old.py":
            node["module"] = bad + ".py"
            node["name"] = bad + ".py" if node["kind"] == "module" else bad
    for proof in graph["evidence"]:
        if proof["path"] == "old.py":
            proof.update(path=bad + ".py", symbol=bad)
    for f in doc["files"]:
        if f["path"] == "old.py":
            f["path"] = bad + ".py"
    store.validate_graph(graph, doc["files"])
    doc["graph_hash"] = store.digest(graph)


def main():
    if not __debug__:
        raise SystemExit("Enable Python assertions")
    OUT.mkdir(exist_ok=True, parents=True)
    moved = "def moved(): return 7\n"
    cases = [
        ("empty", {}, {}),
        ("history", {"app.py":"from old import moved\ndef prior(): return moved()\n",
                     "old.py":moved, "gone.py":"\ndef retired(): pass\n"},
                    {"app.py":"\n\nfrom new import moved\n\ndef current(): return moved()\n",
                     "new.py":moved, "fresh.py":"def created(): pass\n"}),
        ("dense", dense(96), dense(97)),
        ("labels", {"old.py":"def example(): pass\n"}, {"clean.py":"def clean(): pass\n"}),
    ]
    for name, first, second in cases:
        with TemporaryDirectory(dir=ROOT, prefix="p44-") as tmp:
            write_case(Path(tmp), name, first, second)


if __name__ == "__main__":
    main()
