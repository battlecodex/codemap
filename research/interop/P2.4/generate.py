"""Optional offline replay. Run inside the disposable Graphify environment only."""
import hashlib
from importlib.metadata import version
import json
import os
from pathlib import Path
import tempfile


# Same synthetic UTF-8 bytes as the S001 example from P2.3.
SOURCES = {
    "service/store.py": "def fetch_rows(): return []\n",
    "service/routes.py": ("from .store import fetch_rows as fetch\n\ndef list_tickets():\n"
                          "    return fetch()\n\ndef dashboard():\n    return list_tickets()\n"),
    "web/client.ts": "export function loadTickets(){return []}\n",
    "web/api.ts": "export {loadTickets as fetch} from './client';\n",
    "web/Board.tsx": ("import {fetch as load} from './api';\n"
                      "export function Board(){return <p>{load().length}</p>}\n"),
}


def hashes():
    return {path: hashlib.sha256(text.encode()).hexdigest() for path, text in SOURCES.items()}


def generate():
    from graphify.extract import extract
    from graphify.build import build_from_json
    from graphify.export import to_json

    if version("graphifyy") != "0.9.131":
        raise RuntimeError("Unexpected Graphify release")
    previous = Path.cwd()
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        root = base / "fixture"
        try:
            for name, text in SOURCES.items():
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(text.encode())
            os.chdir(root)
            data = extract([root / name for name in sorted(SOURCES)], root=root,
                           cache_root=base / "cache", parallel=False)
            for mode in ("default", "directed"):
                options = {"directed": True} if mode == "directed" else {}
                # Copy input so each build sees the same AST facts.
                graph = build_from_json(json.loads(json.dumps(data)), root=root, **options)
                output = base / (mode + ".json")
                to_json(graph, {}, str(output))
                payload = json.loads(output.read_bytes())
                print(mode.upper() + "=" + json.dumps(payload, sort_keys=True, separators=(",", ":")))
            for name, expected in hashes().items():
                if hashlib.sha256((root / name).read_bytes()).hexdigest() != expected:
                    raise RuntimeError("Fixture changed")
        finally:
            os.chdir(previous)


if __name__ == "__main__":
    generate()
