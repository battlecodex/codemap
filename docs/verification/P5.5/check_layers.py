"""Replay layers on a saved graph. Optional strict local Mermaid render."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
CLI = ROOT / "skills/read-codebase/scripts/read_codebase.py"
sys.path.insert(0, str(ROOT / "tests"))
from layers_fixture import application
from test_operations import state


def replay(base, save):
    root, output = base / "desk", base / "external"
    for file, content in application().items():
        path = root / file
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content.encode())

    def request(action, *flags):
        before = state(root)
        cmd = [sys.executable, "-I", "-B", str(CLI), "--root", str(root), "--output", str(output),
               "--request", "/read-codebase " + action, *flags]
        if action not in ("read", "update"):
            cmd.insert(1, "-S")
        result = subprocess.run(cmd, cwd=root, capture_output=True, check=True, timeout=45)
        assert before == state(root) and not result.stderr and b"PRIVATE_SENTINEL" not in result.stdout
        return result.stdout.decode() if "markdown" in flags else json.loads(result.stdout)["data"]

    saved = request("read", "--profile", "structural")
    (root / "desk/storage.py").unlink()
    request("update")
    (root / "desk/api.py").unlink()
    before = state(output)
    data = request("layers --at S001")
    assert data["active"] == "S002" and data["snapshot"] == "S001"
    assert data["graph_hash"] == saved["manifest"]["graph_hash"]
    assert not request("layers")["diagrams"]["sequence"]["mermaid"]
    for key, layer in data["layers"].items():
        single = request(key + " --at S001")
        for k in layer.keys() - {"limitations"}:
            assert layer[k] == single[k], (key, k)
    assert all(p in saved["graph"]["evidence"] for p in data["evidence"])
    md = request("layers --at S001", "--format", "markdown")
    assert state(output) == before
    assert all(s in md for s in ("POST /tickets", "403", "INFERRED", "onSubmit", "tickets.audit",
                                 "Delivery and consumption unknown", "hooks.invalid"))
    diagrams = [data["diagrams"][k]["mermaid"] for k in ("erd", "sequence")]
    assert all(s and s in md for s in diagrams)
    assert len(data["contracts"]) == 1 and not data["truncated"]
    example = HERE / "example/layers.md"
    if save:
        example.parent.mkdir(exist_ok=True)
        example.write_bytes(md.encode())
    assert example.read_text(encoding="utf8") == md
    print("PASS S001 and S002, unchanged inputs and index, four views, Markdown and diagrams")
    print({k: len(v["facts"]) for k, v in data["layers"].items()}, len(data["evidence"]), "proofs")
    return diagrams


def verify(charts, package, save):
    script = """
import fs from 'node:fs';
const {default: m} = await import(process.argv[1]);
m.initialize({securityLevel: 'strict', startOnLoad: false});
const out = [];
for (const text of JSON.parse(fs.readFileSync(0, 'utf8'))) {
  await m.parse(text);
  out.push((await m.render('diagram' + out.length, text)).svg);
}
console.log(JSON.stringify(out));
"""
    raw = subprocess.run(["node", "--input-type=module", "-e", script, package.resolve(strict=True).as_uri()],
                         input=json.dumps(charts).encode(), stdout=subprocess.PIPE, check=True, timeout=60)
    expected = (("tickets", "users", "owner_id"), ("onSubmit", "POST /tickets", "403", "write tickets"))
    for name, labels, svg in zip(("erd", "sequence"), expected, json.loads(raw.stdout), strict=True):
        root = ET.fromstring(svg)
        assert root.get("data-mermaid-version") == "13.0.0"
        assert not any(e.tag.split("}")[-1] in {"a", "image", "script", "foreignObject"} for e in root.iter())
        actual = "".join("".join(root.itertext()).split())
        assert all("".join(label.split()) in actual for label in labels), actual[-1200:]
        path = HERE / "example" / (name + ".svg")
        if save:
            path.write_bytes(svg.encode("utf8"))
        stored = ET.fromstring(path.read_bytes())
        assert not any(e.tag.split("}")[-1] in {"a", "image", "script", "foreignObject"} for e in stored.iter())
        assert [e.text for e in root.iter() if e.tag.endswith("}text")] == [
            e.text for e in stored.iter() if e.tag.endswith("}text")]
    print("PASS 2 Mermaid SVGs, labels and inert content")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions")
    parser = argparse.ArgumentParser()
    parser.add_argument("--save-example", action="store_true")
    parser.add_argument("--mermaid", type=Path)
    args = parser.parse_args()
    with TemporaryDirectory(dir=ROOT, prefix="p55-") as tmp:
        charts = replay(Path(tmp), args.save_example)
    if args.mermaid:
        verify(charts, args.mermaid, args.save_example)
