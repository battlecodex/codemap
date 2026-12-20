"""Build reproducible, user-scope ZIPs. No installation, downloads or host changes."""
import argparse
from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
import json
import posixpath
from pathlib import Path
import re
import stat
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SOURCE = ROOT / "skills/read-codebase"
NAME = "read-codebase"
COMMAND = ".config/opencode/commands/read-codebase.md"


@dataclass(frozen=True)
class Host:
    title: str
    directory: str
    routing: str
    trigger: str = "/read-codebase"

    @property
    def skill(self):
        return self.directory + "/" + NAME


HOSTS = {
    "claude-code": Host("Claude Code", ".claude/skills",
                        "Resolve the installed skill folder from `${CLAUDE_SKILL_DIR}`. "
                        "Treat any arguments following the slash command as user data."),
    "codex": Host("Codex", ".agents/skills",
                  "Use the skill selected with `$read-codebase` or the skills picker. "
                  "Locate the helper beside the selected SKILL.md, even if multiple skills share its name.",
                  "$read-codebase"),
    "antigravity": Host("Antigravity", ".gemini/config/skills",
                        "Use the local slash command or explicitly select the skill. "
                        "A remote session may not have the local bundle or project."),
    "kiro": Host("Kiro", ".kiro/skills",
                 "Use the text following the skill name in chat or CLI. "
                 "If the selected agent cannot see this skill, report the missing resource."),
    "opencode": Host("OpenCode", ".config/opencode/skills",
                     "Use the base directory returned by the skill tool for ID `read-codebase`. "
                     "If the command is unavailable, explicitly load that skill ID and the requested operation."),
    "hermes": Host("Hermes Agent", ".hermes/skills",
                   "Select the exact installed skill in the active Hermes profile. "
                   "Check that its scripts and the project are accessible on the same terminal backend."),
}

# No recursive checkout walk. New runtime files require an explicit review.
PACKAGE_DOCS = ("LICENSE", "THIRD_PARTY_NOTICES.txt")
MODULES = """
architecture ask backend backend_syntax baseline changes comparison control database database_syntax
events events_syntax evidence_report flow flow_report flow_trace frontend git_metadata graph_query
history ignore_rules impact impact_boundaries impact_report inventory layer_report layers module_paths
onboarding operations python_structure read_codebase reports resolver snapshot_store structure
typescript_structure verify viewer
""".split()
GUIDES = ("history", "graph", "layers", "evidence", "compatibility")
CORE = ("SKILL.md", "scripts/requirements-structural.txt", "assets/viewer.html", "assets/viewer.js",
        "assets/viewer.css", *("scripts/" + name + ".py" for name in MODULES),
        *("references/" + name + ".md" for name in GUIDES))


def read_file(base, relative):
    path = base / relative
    if path.resolve(strict=True) != path.absolute() or not path.is_file() or path.stat().st_nlink != 1:
        raise ValueError("Unsafe package input: " + relative)
    return path.read_bytes()


def instructions(host):
    return f"""## {host.title} adapter

Invoke `{host.trigger} quick` to preview, `{host.trigger} read` to save and `{host.trigger} update` to refresh.
{host.routing} The default user path is `~/{host.skill}`. Resolve `<skill-dir>` from this installed SKILL.md.

For routed requests, pass the full invocation or its nonempty suffix to [the adapter](scripts/host_request.py) on UTF-8 stdin. Send `{host.trigger}` for an explicit bare invocation. Preserve the user's quoted operands. This adapter registers no short aliases. Use the full invocation if a name is reserved or ambiguous.

```text
python -I -B "<skill-dir>/scripts/host_request.py" --root "<project-dir>" --output "<data-dir>"
```

Close stdin. The adapter supplies `--request`. Pass flags such as `--profile structural` separately. Direct helper examples below show the underlying CLI protocol.

"""


def validate_links(files):
    for name, body in files.items():
        if not name.endswith(".md"):
            continue
        for link in re.findall(r"\[[^\]]*\]\(([^)]+)\)", body.decode()):
            resolved = posixpath.normpath(posixpath.join(posixpath.dirname(name), link.split("#")[0]))
            if resolved not in files:
                raise ValueError(f"Missing local link in {name}: {link}")
    entry = files["SKILL.md"].decode()
    if not entry.startswith("---\nname: read-codebase\ndescription: ") or len(entry.encode()) > 24000:
        raise ValueError("Invalid skill metadata or size")
    for guide in GUIDES:
        if f"](references/{guide}.md)" not in entry:
            raise ValueError("Unreachable guide: " + guide)


def archive(host_id, source=SOURCE):
    host = HOSTS[host_id]
    files = {name: read_file(source, name) for name in CORE}
    for name in PACKAGE_DOCS:
        body = read_file(ROOT, name)
        if not body.strip():
            raise ValueError("Empty package document: " + name)
        files[name] = body
    entry = files["SKILL.md"].decode().replace("\r\n", "\n")
    heading = "## Select the request"
    if entry.count(heading) != 1:
        raise ValueError("Missing canonical routing section")
    files["SKILL.md"] = entry.replace(heading, instructions(host) + heading).encode()
    wrapper = read_file(HERE, "host_request.py")
    if wrapper.count(b"@TRIGGER@") != 1:
        raise ValueError("Invalid adapter template")
    files["scripts/host_request.py"] = wrapper.replace(b"@TRIGGER@", host.trigger.encode())
    if host_id == "codex":
        files["agents/openai.yaml"] = read_file(source, "agents/openai.yaml")
    validate_links(files)
    members = {host.skill + "/" + name: body for name, body in files.items()}
    if host_id == "opencode":
        members[COMMAND] = read_file(HERE, "opencode.md")
    buffer = BytesIO()
    with ZipFile(buffer, "w") as bundle:
        for name, body in sorted(members.items()):
            info = ZipInfo(name)
            info.create_system = 3
            info.external_attr = (stat.S_IFREG | 0o644) << 16
            bundle.writestr(info, body, compress_type=ZIP_DEFLATED, compresslevel=9)
    return buffer.getvalue()


def write_packages(output):
    packages = {host_id: archive(host_id) for host_id in HOSTS}
    output.mkdir()
    manifest = {"schema": 1, "name": NAME, "scope": "user", "packages": {}}
    for host_id, blob in packages.items():
        host = HOSTS[host_id]
        filename = NAME + "-" + host_id + ".zip"
        with (output / filename).open("xb") as stream:
            stream.write(blob)
        manifest["packages"][host_id] = dict(archive=filename, sha256=sha256(blob).hexdigest(),
                                             skill=host.skill, trigger=host.trigger,
                                             command=COMMAND if host_id == "opencode" else None)
    with (output / "manifest.json").open("x", encoding="utf8", newline="\n") as stream:
        json.dump(manifest, stream, sort_keys=True, indent=2)
        stream.write("\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "dist", help="New folder with an existing parent")
    args = parser.parse_args()
    write_packages(args.output)
    print("Built", len(HOSTS), "packages and manifest.json")
