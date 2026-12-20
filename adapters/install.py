"""Manage one read-codebase package in an explicit home. Preview unless --apply is given."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import shutil
import stat
import sys
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_packages as build

RECEIPT = ".read-codebase-install.json"


class Conflict(Exception):
    """A precondition failed. Never overwrite an unrelated installation."""


def check(path):
    """Check one component without following links. Call parents first."""
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise Conflict("linked_path")
    if stat.S_ISDIR(info.st_mode):
        return "dir"
    if stat.S_ISREG(info.st_mode) and info.st_nlink == 1:
        return "file"
    raise Conflict("unsafe_file")


def destination(home, relative):
    path = home
    for part in Path(relative).parts[:-1]:
        path /= part
        if check(path) == "file":
            raise Conflict("blocked_parent")
    return home / relative


def package(dist, key):
    # Paths and bytes come from the trusted checkout, never from manifest fields.
    filename = f"read-codebase-{key}.zip"
    blob = (dist / filename).read_bytes()
    manifest = json.loads((dist / "manifest.json").read_bytes())
    if blob != build.archive(key) or manifest["packages"][key]["sha256"] != sha256(blob).hexdigest():
        raise Conflict("unverified_package")
    with ZipFile(BytesIO(blob)) as archive:
        return {name: archive.read(name) for name in archive.namelist()}


def receipt(key, members):
    hashes = {name: sha256(body).hexdigest() for name, body in members.items()}
    return (json.dumps({"schema": 1, "host": key, "files": hashes}, sort_keys=True, indent=2) + "\n").encode()


def inspect_install(home, key, targets):
    skill = targets[0]
    kind = check(skill)
    command = targets[1] if len(targets) > 1 else None
    command_kind = check(command) if command else None
    if kind is None and not command_kind:
        return None
    if kind != "dir" or check(skill / RECEIPT) != "file":
        raise Conflict("unmanaged_destination")
    if command and command_kind != "file":
        raise Conflict("command_conflict")

    # Never use a receipt as a list of paths to modify. Recompute it from the
    # actual tree, including the OpenCode command outside the skill folder.
    record = (skill / RECEIPT).read_bytes()
    try:
        recorded = json.loads(record)["files"]
    except (ValueError, KeyError, TypeError) as exc:
        raise Conflict("local_changes") from exc
    prefix = build.HOSTS[key].skill
    if not isinstance(recorded, dict) or not {prefix + "/SKILL.md", prefix + "/scripts/host_request.py"} <= recorded.keys():
        raise Conflict("local_changes")
    entries = {}
    pending = [skill]
    while pending:
        directory = pending.pop()
        children = list(directory.iterdir())
        if not children:
            raise Conflict("local_changes")
        for child in children:
            if child == skill / RECEIPT:
                continue
            if check(child) == "dir":
                pending.append(child)
            else:
                name = child.relative_to(home).as_posix()
                if name not in recorded:
                    raise Conflict("local_changes")
                entries[name] = child.read_bytes()
    if command:
        entries[build.COMMAND] = command.read_bytes()
    expected = receipt(key, entries)
    if expected != record:
        raise Conflict("local_changes")
    return expected


def publish(source, target):
    if check(target) is not None:
        raise Conflict("destination_busy")
    source.rename(target)


def commit(home, key, targets, current, members, desired):
    work = home / (".read-codebase-" + key + ".txn")
    work.mkdir()  # Exclusive per-host lock. Never reuse an interrupted transaction.
    stage, backup = work / "stage", work / "backup"
    moved, added = [], []
    try:
        if desired:
            for name, body in members.items():
                path = stage / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(body)
            (stage / build.HOSTS[key].skill / RECEIPT).write_bytes(desired)
        for target in targets:
            destination(home, target.relative_to(home))
        if inspect_install(home, key, targets) != current:
            raise Conflict("destination_changed")
        if current:
            backup.mkdir()
            for target in targets:
                saved = backup / target.name
                target.rename(saved)
                moved.append((saved, target))
        if desired:
            for target in targets:
                target.parent.mkdir(parents=True, exist_ok=True)
                staged = stage / target.relative_to(home)
                publish(staged, target)
                added.append((target, staged))
        if inspect_install(home, key, targets) != desired:
            raise Conflict("verification_failed")
    except BaseException:
        # If restoration itself fails, keep the transaction and backups intact.
        for source, target in reversed(added):
            source.rename(target)
        for source, target in reversed(moved):
            if check(target) is not None:
                raise Conflict("recovery_required")
            source.rename(target)
        shutil.rmtree(work)
        raise
    shutil.rmtree(work)


def manage(home, key, action, dist, apply=False):
    host = build.HOSTS[key]
    if (not home.is_absolute() or home == home.parent or ".." in home.parts
            or check(home) != "dir" or home.resolve(strict=True) != home):
        raise Conflict("invalid_home")
    if check(home / (".read-codebase-" + key + ".txn")) is not None:
        raise Conflict("recovery_required")
    targets = [destination(home, host.skill)]
    if key == "opencode":
        targets.append(destination(home, build.COMMAND))
    current = inspect_install(home, key, targets)
    members, desired = {}, None
    if action == "uninstall":
        if not current:
            return "absent"
    elif action in ("install", "upgrade"):
        members = package(dist, key)
        desired = receipt(key, members)
        if current == desired:
            return "unchanged"
        if current and action == "install":
            raise Conflict("upgrade_required")
        if not current and action == "upgrade":
            raise Conflict("install_required")
    else:
        raise Conflict("unknown_action")
    if apply:
        commit(home, key, targets, current, members, desired)
    return action


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("action", choices=("install", "upgrade", "uninstall"))
    parser.add_argument("--host", choices=tuple(build.HOSTS), required=True)
    parser.add_argument("--home", type=Path, required=True, help="Existing absolute user profile directory")
    parser.add_argument("--dist", type=Path, default=build.ROOT / "dist")
    parser.add_argument("--apply", action="store_true", help="Commit the requested change")
    args = parser.parse_args()
    host = build.HOSTS[args.host]
    result = dict(host=args.host, skill=host.skill, trigger=host.trigger, aliases=False,
                  command=build.COMMAND if args.host == "opencode" else None, changed=False)
    try:
        action = manage(args.home, args.host, args.action, args.dist, args.apply)
    except (Conflict, OSError, KeyError, ValueError, TypeError) as exc:
        if args.apply and isinstance(exc, OSError):
            result["changed"] = None
        print(json.dumps(dict(result, status="error", action=str(exc) if isinstance(exc, Conflict) else "io_error")))
        return 1
    result.update(status="ok", action=action, changed=args.apply and action in ("install", "upgrade", "uninstall"))
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
