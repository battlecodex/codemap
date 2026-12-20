"""Offline P4.1 replay. Mermaid 13 is optional and only used for SVG verification."""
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
from ticket_fixture import ticket_sources
from test_operations import state


def replay(base, save):
    root, output = base / "tickets", base / "external"
    root.mkdir()

    def request(action, *flags):
        before = state(root)
        command = [sys.executable, "-I", "-B", str(CLI), "--root", str(root), "--output", str(output),
                   "--request", "/read-codebase " + action, *flags]
        result = subprocess.run(command, cwd=root, capture_output=True, check=True, timeout=45)
        assert before == state(root)
        return result.stdout.decode() if "markdown" in flags else json.loads(result.stdout)["data"]

    saved = {}
    for stage in "ABC":
        for name, source in ticket_sources(stage).items():
            path = root / name
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(source.encode())
        data = request("read", "--profile", "structural") if stage == "A" else request("update")
        saved[data["manifest"]["snapshot"]] = data

    before = state(output)
    charts = []
    for version in ("S001", "S003"):
        action = "architecture --at " + version
        data = request(action)
        md = request(action, "--format", "markdown").replace(data["project"], "P-tickets")
        source = saved[version]
        assert data["snapshot"] == version and data["active"] == "S003"
        assert data["graph_hash"] == source["manifest"]["graph_hash"] and not data["truncated"]
        assert all(p in source["graph"]["evidence"] for p in data["evidence"])
        assert "| `service/app.py` | L3 | `FastAPI` |" in md
        assert "| `web/Board.tsx` | L5 | `unnamed call` |" in md
        modules = data["views"]["modules"]
        names = {n["id"]: n["path"] for n in modules["nodes"]}
        assert set(names.values()) == set(ticket_sources("A" if version == "S001" else "C"))
        assert not data["views"]["system"]["links"]
        expected = {("web/Board.tsx", "web/client.ts"), ("service/routes.py", "service/store.py")}
        if version == "S003":
            expected.update({("service/routes.py", "service/policy.py"), ("service/routes.py", "service/events.py")})
        assert {(names[e["source"]], names[e["target"]]) for e in modules["links"]
                if e["counts"].get("calls")} == expected
        for view in data["views"].values():
            assert view["mermaid"] in md and view["table"] in md
            charts.append(view)
        path = HERE / "example" / (version + ".md")
        if save:
            path.parent.mkdir(exist_ok=True)
            with path.open("x", encoding="utf-8", newline="\n") as stream:
                stream.write(md)
        assert path.read_text(encoding="utf-8") == md
        print(version, len(names), "modules,", len(modules["links"]), "links,", len(data["evidence"]), "proofs")
    assert state(output) == before
    # Exercise an actual cross-folder dependency and an untrusted label separately.
    (root / "worker/bridge.py").write_bytes(b"from service.store import fetch_rows\nfetch_rows()\n")
    (root / "bad]%%{init}#quot;```.py").write_bytes(b"pass")
    request("update")
    extra = request("architecture")["views"]
    assert len(extra["system"]["links"]) == 1
    return charts + list(extra.values())


def verify_svg(charts, package):
    # Node receives generated diagram text as data on stdin, never as program text.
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
                         input=json.dumps([v["mermaid"] for v in charts]).encode(),
                         stdout=subprocess.PIPE, check=True, timeout=60)
    for view, svg in zip(charts, json.loads(raw.stdout), strict=True):
        root = ET.fromstring(svg)
        assert root.get("data-mermaid-version") == "13.0.0"
        assert not any(e.tag.split("}")[-1] in {"a", "image", "script", "foreignObject"} for e in root.iter())
        groups = list(root.iter("{http://www.w3.org/2000/svg}g"))
        def text(group):
            return "".join("".join(group.itertext()).split())
        nodes = {g.get("data-id"): text(g) for g in groups if g.get("data-ast", "").startswith("n:")}
        assert nodes == {n["id"]: "".join(n["label"].split()) for n in view["nodes"]}
        labels = {g.get("data-id"): text(g) for g in groups if g.get("class") == "edgeLabel"}
        links = {g.get("data-ast"): labels[g.get("data-id")] for g in groups
                 if g.get("data-ast", "").startswith("e:")}
        assert links == {"e:" + e["source"] + ">" + e["target"]: "".join(e["label"].split())
                         for e in view["links"]}
    print("PASS", len(charts), "Mermaid SVG renders with expected nodes and directed labels")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable Python assertions.")
    parser = argparse.ArgumentParser()
    parser.add_argument("--save-example", action="store_true")
    parser.add_argument("--mermaid", type=Path, help="Local Mermaid 13.0.0 dist/index.js for SVG checks")
    args = parser.parse_args()
    with TemporaryDirectory(dir=ROOT, prefix="p41-") as temp:
        charts = replay(Path(temp), args.save_example)
        print("PASS snapshot replay and Markdown examples")
        if args.mermaid:
            verify_svg(charts, args.mermaid)
        else:
            print("SVG verification skipped. Supply --mermaid to render locally.")
