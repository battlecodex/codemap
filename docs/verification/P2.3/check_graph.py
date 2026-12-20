"""Independent export checks and a traversal-budget regression, no database required."""
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "skills/read-codebase/scripts"))
from graph_query import MAX_VISITS, shortest


def check_export():
    data = json.loads((HERE / "example/graph.json").read_bytes())
    graph = data["graph"]
    raw = json.dumps(graph, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode()
    assert sha256(raw).hexdigest() == data["graph_hash"]
    assert data["snapshot"] == "S001"
    nodes = {n["id"]: n["name"] for n in graph["nodes"]}
    proofs = {p["id"]: p for p in graph["evidence"]}
    assert len(nodes) == len(graph["nodes"]) == 10
    assert len(proofs) == len(graph["evidence"])
    calls = {}
    for edge in graph["edges"]:
        src, dst = nodes[edge["source"]], nodes[edge["target"]]
        assert set(edge["evidence"]) <= proofs.keys()
        if edge["kind"] == "calls":
            sites = [proofs[i] for i in edge["evidence"] if proofs[i].get("role") == "call"]
            calls[src, dst] = [(p["path"], p["lines"]) for p in sites]
    assert calls == {
        ("dashboard", "list_tickets"): [("service/routes.py", [7, 7])],
        ("list_tickets", "fetch_rows"): [("service/routes.py", [4, 4])],
        ("Board", "loadTickets"): [("web/Board.tsx", [2, 2])],
    }
    report = (HERE / "example/path.md").read_text(encoding="utf8")
    assert data["graph_hash"] in report and "Active snapshot · S002" in report
    print("PASS S001 export, digest, 10 nodes, 3 evidenced calls, S002 active")


def check_bound():
    links = [dict(source=0, target=i) for i in range(1, MAX_VISITS + 2)]
    assert shortest(links, 0, MAX_VISITS, 1)[0] == [0, MAX_VISITS]
    assert shortest(links, 0, MAX_VISITS + 1, 1) == (None, [], True)
    print("PASS bounded path at", MAX_VISITS, "edge visits")


if __name__ == "__main__":
    check_export()
    check_bound()
