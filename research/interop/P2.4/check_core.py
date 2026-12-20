"""Check the manual P2 structural oracle on the same synthetic inputs, without Graphify."""
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from generate import SOURCES, hashes

CLI = HERE.parents[2] / "skills/read-codebase/scripts/read_codebase.py"
EXPECTED = {
    ("service/store.py", "declares", "fetch_rows"),
    ("service/routes.py", "declares", "list_tickets"),
    ("service/routes.py", "declares", "dashboard"),
    ("web/Board.tsx", "declares", "Board"),
    ("web/client.ts", "declares", "loadTickets"),
    ("service/routes.py", "imports", "fetch_rows"),
    ("web/Board.tsx", "imports", "loadTickets"),
    ("web/api.ts", "reexports", "loadTickets"),
    ("Board", "calls", "loadTickets"),
    ("list_tickets", "calls", "fetch_rows"),
    ("dashboard", "calls", "list_tickets"),
}


def verify(graph):
    labels = {node["id"]: node["name"] for node in graph["nodes"]}
    assert len(labels) == len(set(labels.values())) == len(graph["nodes"]) == 10
    observed = {(labels[e["source"]], e["kind"], labels[e["target"]]) for e in graph["edges"]}
    assert len(observed) == len(graph["edges"]) and observed == EXPECTED
    assert not graph["unresolved"] and not graph["cycles"]
    evidence = {item["id"]: item for item in graph["evidence"]}
    for group in ("nodes", "edges", "imports", "exports"):
        for item in graph[group]:
            assert item["evidence"] and set(item["evidence"]) <= evidence.keys()
            assert all(item[k] in labels for k in ("source", "target", "module_id") if k in item)
    for edge in graph["edges"]:
        if edge["kind"] == "calls":
            assert any(evidence[k].get("role") == "call" for k in edge["evidence"])
    return {key: [{k: v for k, v in row.items() if k != "evidence"} for row in graph[key]]
            for key in ("nodes", "edges")}


def run():
    assert importlib.util.find_spec("graphify") is None, "Use the isolated core environment"
    reference = json.loads((HERE.parents[2] / "docs/verification/P2.3/example/graph.json").read_bytes())
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        root = Path(tmp) / "fixture"
        output = Path(tmp) / "index"
        for name, text in SOURCES.items():
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(text.encode())

        def read():
            command = [sys.executable, "-I", "-B", str(CLI), "--root", str(root), "--output", str(output),
                       "--request", "/read-codebase read", "--profile", "structural"]
            data = json.loads(subprocess.check_output(command, cwd=root, timeout=60))["data"]
            assert {f["path"]: f["hash"] for f in data["manifest"]["files"]} == {
                name: sha256((root / name).read_bytes()).hexdigest() for name in SOURCES}
            return data["graph"]

        original = read()
        # Keep the frozen P2 oracle intact. P5 added four layer collections and
        # one TSX component with a separate line of evidence for this fixture.
        board, = [node for node in reference["graph"]["nodes"] if node["name"] == "Board"]
        proof = dict(id="E-112fdbb25ddd98cf50c28e6e089effa1538b1a35ed49db0b6f0f21983f223219",
                     path="web/Board.tsx", hash=hashes()["web/Board.tsx"], symbol="component",
                     lines=[2, 2], role="frontend")
        component = dict(source=board["id"], kind="component", evidence=[proof["id"]], status="INFERRED")
        expected = dict(reference["graph"], frontend=[component], backend=[], database=[], events=[])
        expected["evidence"] = sorted(expected["evidence"] + [proof], key=lambda row: row["id"])
        assert original == expected
        assert {p["path"]: p["hash"] for p in original["evidence"]} == hashes()
        facts = verify(original)
        for name in SOURCES:
            path = root / name
            path.write_bytes(b"\n" + path.read_bytes())
        shifted = read()
        assert verify(shifted) == facts and shifted["evidence"] != original["evidence"]
        assert {(p["path"], p["symbol"], p["lines"][0] + 1) for p in original["evidence"]
                if p.get("role") == "call"} == {
                    (p["path"], p["symbol"], p["lines"][0]) for p in shifted["evidence"] if p.get("role") == "call"}
        print("PASS core without Graphify: 5 files, 10 stable nodes, 11/11 exact edges, shifted call evidence")


if __name__ == "__main__":
    run()
