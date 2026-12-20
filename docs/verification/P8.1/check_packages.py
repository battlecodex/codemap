"""Check generated packages against trusted sources and run synthetic CLI smoke tests."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import yaml

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "adapters"))
import build_packages as build


def validate(skill, validator):
    result = subprocess.run([sys.executable, "-B", str(validator), str(skill)],
                            capture_output=True, timeout=30)
    if result.returncode:
        raise ValueError(result.stdout.decode(errors="replace")[:300])
    entry = (skill / "SKILL.md").read_text(encoding="utf8")
    _, metadata, body = entry.split("---", 2)
    fields = yaml.safe_load(metadata)
    assert fields["name"] == skill.name == "read-codebase"
    assert 1 <= len(fields["description"]) <= 1024 and len(body.encode()) < 24000
    assert len(body.splitlines()) < 500
    assert "--request -" in body and "AMBIGUOUS_ROOT" in body
    for path in skill.glob("scripts/*.py"):
        compile(path.read_bytes(), path.name, "exec")
    return body


def replay(python, host, skill, base, project):
    data = base / "external data"
    helper = skill / "scripts/host_request.py"

    def run(action, *flags):
        cmd = [str(python), "-I", "-B", str(helper), "--root", str(project), "--output", str(data), *flags]
        proc = subprocess.run(cmd, cwd=base, input=(host.trigger + " " + action).encode(),
                              capture_output=True, timeout=60)
        if proc.returncode or proc.stderr:
            raise AssertionError((host.title, action, proc.returncode, proc.stderr[:250], proc.stdout[:250]))
        assert b"SYNTHETIC_MARKER" not in proc.stdout
        result = json.loads(proc.stdout)
        assert result["status"] == "ok"
        return result["data"]

    assert run("quick")["summary"] == "preview" and not data.exists()
    read = run("deep", "--save-reports")
    assert read["manifest"]["snapshot"] == "S001" and read["analysis"]["parsed"] == 3
    update = run("update")
    assert update["run"]["actual"] == "reuse" and update["run"]["metrics"]["parsed"] == 0
    assert update["graph"] == read["graph"]
    assert run("index --at S002")["reusable"]
    assert run("verify")["freshness"] == "current"
    run("diff S001 S002")
    run("architecture --at S002", "--save-viewer")
    saved = run("graph export --at S002", "--save-graph")
    assert saved["graph"] == read["graph"]
    folder = data / read["manifest"]["project"]
    assert (folder / "reports/S001/INDEX.md").is_file()
    assert (folder / "exports/S002/graph.json").is_file()
    html = (folder / "reports/S002/graph.html").read_text(encoding="utf8")
    assert "default-src 'none'" in html and "@SCRIPT@" not in html and "@DATA@" not in html
    assert all(b"SYNTHETIC_MARKER" not in p.read_bytes() for p in folder.rglob("*") if p.is_file())
    return saved["graph_hash"]


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--validator", required=True, type=Path, help="Trusted Skill Creator quick_validate.py")
    args.add_argument("--python", type=Path, required=True, help="Python 3.12 with the pinned parsers")
    args.add_argument("--dist", type=Path, default=ROOT / "dist")
    opts = args.parse_args()
    validator = opts.validator.absolute()
    python = opts.python.absolute()
    validate(build.SOURCE, validator)
    print("PASS canonical skill")
    manifest = json.loads((opts.dist / "manifest.json").read_bytes())
    assert manifest["scope"] == "user" and set(manifest["packages"]) == set(build.HOSTS)
    fingerprints = set()
    with TemporaryDirectory(dir=ROOT, prefix="P81 staged Ω ") as tmp:
        project = Path(tmp) / "test project"
        project.mkdir()
        for name, contents in {
            "store.py": "def read_rows(): return []\n",
            "client.ts": "export function load(){ return 1 }\n",
            "Board.tsx": 'import {load} from "./client"\nexport function Board(){return <p>A & B {load()}</p>}\n',
            ".env": "SECRET=SYNTHETIC_MARKER",
        }.items():
            (project / name).write_bytes(contents.encode())

        def state():
            return {p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in project.iterdir()}

        initial = state()
        for key, host in build.HOSTS.items():
            record = manifest["packages"][key]
            filename = f"read-codebase-{key}.zip"
            assert record["archive"] == filename and record["skill"] == host.skill
            assert record["trigger"] == host.trigger
            path = opts.dist / filename
            blob = path.read_bytes()
            # No extraction or execution until verified against the local trusted build.
            if sha256(blob).hexdigest() != record["sha256"] or blob != build.archive(key):
                raise ValueError("Unverified archive")
            stage = Path(tmp) / key
            with ZipFile(path) as archive:
                assert archive.testzip() is None
                archive.extractall(stage)
            skill = stage / host.skill
            body = validate(skill, validator)
            assert host.trigger + " update" in body and host.skill in body
            assert "scripts/host_request.py" in body and "@TRIGGER@" not in body
            if key == "codex":
                meta = yaml.safe_load((skill / "agents/openai.yaml").read_bytes())["interface"]
                assert meta["display_name"] == "Read Codebase" and 25 <= len(meta["short_description"]) <= 64
            if key == "opencode":
                command = (stage / build.COMMAND).read_text(encoding="utf8")
                _, header, template = command.split("---", 2)
                assert yaml.safe_load(header)["description"] and template.count("$ARGUMENTS") == 1
                assert "read-codebase" in template and "!`" not in template
            fingerprints.add(replay(python, host, skill, stage, project))
            assert state() == initial
            print("PASS", key, "metadata, layout, quick, deep, update, index, verify, diff, viewer and export")
    assert len(fingerprints) == 1
    print("PASS six matching graph digests, unchanged synthetic input")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions")
    main()
