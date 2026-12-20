"""Audit local release packages, pinned parser notices and runtime imports."""
import argparse
import ast
from hashlib import sha256
from importlib.metadata import distribution
from io import BytesIO
import json
from pathlib import Path
import sys
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "adapters"))
import build_packages as build

NOTICES = "THIRD_PARTY_NOTICES.txt"
PARSERS = {"tree-sitter": "0.27.0", "tree-sitter-typescript": "0.23.2"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def imports(folder):
    files = list(folder.glob("*.py"))
    names = set()
    for path in files:
        for node in ast.walk(ast.parse(path.read_bytes())):
            if isinstance(node, ast.Import):
                names.update(entry.name.split(".")[0] for entry in node.names)
            if isinstance(node, ast.ImportFrom):
                names.add((node.module or "").split(".")[0])
    return names - sys.stdlib_module_names - {path.stem for path in files}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dist", type=Path, default=ROOT / "dist")
    folder = parser.parse_args().dist
    scripts = build.SOURCE / "scripts"
    # host_request.py is installed next to the project's own CLI.
    require(imports(build.HERE) == {"read_codebase"} and "read_codebase" in build.MODULES,
            "review adapter dependencies")
    require(imports(scripts) == {name.replace("-", "_") for name in PARSERS}, "review runtime imports")
    pins = (scripts / "requirements-structural.txt").read_text(encoding="utf8").splitlines()
    require(pins == [f"{name}=={pin}" for name, pin in PARSERS.items()], "review parser requirements")
    license_text = (ROOT / "LICENSE").read_text(encoding="utf8")
    require(license_text.startswith("MIT License\n\nCopyright (c) 2026 BattleCodex\n\n")
            and "Permission is hereby granted, free of charge," in license_text
            and license_text.rstrip().endswith("USE OR OTHER DEALINGS IN THE\nSOFTWARE."),
            "review project license or owner")
    notices = (ROOT / NOTICES).read_text(encoding="utf8")
    for name, pin in PARSERS.items():
        package = distribution(name)
        require(package.version == pin, "wrong installed version for " + name)
        license_file, = [p.locate() for p in package.files if p.name == "LICENSE"]
        license_text = license_file.read_text(encoding="utf8")
        require(license_text.strip() and license_text in notices and f"{name} {pin}" in notices,
                "review attribution for " + name)
        print("PASS", name, pin, "license SHA-256 (LF)", sha256(license_text.encode()).hexdigest())

    manifest = json.loads((folder / "manifest.json").read_bytes())
    require(manifest["schema"] == 1 and manifest["name"] == "read-codebase" and manifest["scope"] == "user",
            "manifest identity")
    require(set(manifest["packages"]) == set(build.HOSTS) and len(build.HOSTS) == 6, "host inventory")
    expected = {f"read-codebase-{host}.zip" for host in build.HOSTS} | {"manifest.json"}
    require({p.name for p in folder.iterdir()} == expected, "unexpected distribution files")
    for key, host in build.HOSTS.items():
        filename = f"read-codebase-{key}.zip"
        blob = build.read_file(folder, filename)
        entry = manifest["packages"][key]
        require(entry == dict(archive=filename, sha256=sha256(blob).hexdigest(), skill=host.skill,
                              trigger=host.trigger, command=build.COMMAND if key == "opencode" else None),
                "manifest mismatch for " + key)
        require(blob == build.archive(key), "rebuild mismatch for " + key)
        with ZipFile(BytesIO(blob)) as archive:
            prefix = host.skill + "/"
            required = {prefix + path for path in build.CORE}
            required.update({prefix + "LICENSE", prefix + NOTICES, prefix + "scripts/host_request.py"})
            if key == "codex":
                required.add(prefix + "agents/openai.yaml")
            if key == "opencode":
                required.add(build.COMMAND)
            require(len(archive.namelist()) == len(required) and set(archive.namelist()) == required, key)
            for name in required:
                archive.read(name).decode("utf8")
            require(archive.read(prefix + "LICENSE") == (ROOT / "LICENSE").read_bytes(), "license drift")
            require(archive.read(prefix + NOTICES) == (ROOT / NOTICES).read_bytes(), "notice drift")
        print("PASS", key, len(required), "members, MIT license, notices, manifest and trusted rebuild")


if __name__ == "__main__":
    main()
