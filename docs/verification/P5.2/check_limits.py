"""Exercise traversal limits with synthetic routers. No FastAPI installation needed."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "skills/read-codebase/scripts"))
from baseline import create
from graph_query import execute


def check(folder, code):
    root, output = folder / "sample", folder / "index"
    root.mkdir(parents=True)
    (root / "main.py").write_bytes(("from fastapi import FastAPI, APIRouter\napp = FastAPI()\n" + code).encode())
    result = create(root, output, requested="read", structural=True)
    assert result["status"] == "ok", result["diagnostics"]
    view = execute(root, output, None, None, False, action="backend")
    assert view["status"] == "ok" and view["data"]["truncated"]
    return view["data"]


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable Python assertions")
    with TemporaryDirectory(dir=ROOT, prefix="p52-limits-") as tmp:
        folder = Path(tmp)
        code = "r0 = APIRouter()\n@r0.get('/deep')\ndef load(): pass\n"
        for i in range(1, 34):
            code += f"r{i} = APIRouter()\nr{i}.include_router(r{i-1})\n"
        view = check(folder / "deep", code + "app.include_router(r33)\n")
        assert not view["endpoints"]
        assert any(u["reason"] == "router_limit" for u in view["unresolved"])
        code = "r0 = APIRouter()\n@r0.get('/items')\ndef load(): pass\n"
        for i in range(1, 11):
            code += f"r{i} = APIRouter()\n"
            for prefix in ("a", "b"):
                code += f"r{i}.include_router(r{i-1}, prefix='/{prefix}')\n"
        view = check(folder / "wide", code + "app.include_router(r10)\n")
        assert len(view["endpoints"]) == len({e["id"] for e in view["endpoints"]}) == 1000
        print("PASS router depth and 1,000 endpoint limit with explicit truncation")
