"""Bounded traversal probe with a cycle and unrelated HTTP wrappers."""
from pathlib import Path
from tempfile import TemporaryDirectory
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "skills/read-codebase/scripts"))
from baseline import create
from graph_query import execute
from reports import markdown


def check(root, output):
    (root / "app").mkdir(parents=True)
    code = """export default function Page(){return <button onClick={submit}/> }
function submit(){load0(); cycle(); get("key")}
function cycle(){submit()}
function get(id:string){return fetch(process.env.URL + "/api?token=PRIVATE_SENTINEL",{method:"PATCH"})}
"""
    code += "".join("function load%d(){load%d()}\n" % (i, i+1) for i in range(36))
    code += 'function load36(){fetch("/more")}\n'
    code += "".join('function spare%d(){fetch("/extra")}\n' % i for i in range(250))
    (root / "app/page.tsx").write_text(code, encoding="utf8")
    cap = create(root, output, requested="read", structural=True)
    assert cap["status"] == "ok", cap["diagnostics"]
    result = execute(root, output, None, None, False, action="frontend")
    data = result["data"]
    assert data and "PRIVATE_SENTINEL" not in str(data)
    requests = [f for f in data["facts"] if f["kind"] == "request"]
    assert len(requests) == 252 and sum(f["linked_to_ui"] for f in requests) == 2
    deep, = [f for f in requests if f["path"] == "/more"]
    assert deep["via_truncated"] and deep["via"] is None
    shallow, = [f for f in requests if f["path"] == "/api"]
    assert shallow["via"] and shallow["method"] == "PATCH" and "env" in shallow["unknown"]
    assert "Showing 100 of" in markdown(result)
    print("PASS", len(data["facts"]), "facts, 250 detached clients, cycle, depth, env and Markdown")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable Python assertions")
    with TemporaryDirectory(dir=ROOT, prefix="p51-limits-") as tmp:
        check(Path(tmp) / "sample", Path(tmp) / "index")
