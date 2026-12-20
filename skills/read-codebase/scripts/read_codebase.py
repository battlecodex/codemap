"""Read or update snapshots, compare versions and query saved graphs."""
import argparse
import json
import os
from pathlib import Path
import re
import sys

SIMPLE = {"read", "update", "quick", "deep", "history", "status"}
VIEWS = {"graph", "architecture", "frontend", "backend", "database", "events", "layers", "verify", "index"}
TEXT = {"flow", "impact", "ask"}
ACTIONS = SIMPLE | VIEWS | TEXT | {"show", "diff"}
ALIASES = {"/read": "read", "/update": "update"}
SNAPSHOT = re.compile(r"S(?:[0-9]{3}|[1-9][0-9]{3,})")
MAX_REQUEST = 65536


class Rejected(Exception):
    def __init__(self, code="INVALID_ARGUMENT", message="Invalid request. See --help.", operation=None):
        super().__init__(message)
        self.code = code
        self.operation = operation


class Options(argparse.ArgumentParser):
    def error(self, message):
        # argparse may include private arguments in its default error message.
        raise Rejected()


def options(argv):
    parser = Options(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--request", action="append",
                        help="One skill invocation. Use - to read UTF-8 from stdin.")
    mode.add_argument("--inventory", action="count", default=0,
                      help="Enumerate the selected project without creating a snapshot.")
    mode.add_argument("--baseline", action="count", default=0,
                      help="Publish a full inventory snapshot in the external data directory.")
    mode.add_argument("--recover", action="count", default=0,
                      help="Open an existing writable index for SQLite rollback and integrity checks only.")
    parser.add_argument("--root", action="append", help="Explicit existing project directory.")
    parser.add_argument("--output", action="append", help="External data directory. Overrides READ_CODEBASE_HOME.")
    parser.add_argument("--check", action="count", default=0, help="Only validate the request and paths.")
    parser.add_argument("--profile", choices=("inventory", "structural"), action="append",
                        help="Read/update depth. Updates inherit the active profile, otherwise inventory.")
    parser.add_argument("--format", choices=("json", "markdown"), action="append",
                        help="Stdout format for skill requests (default: json).")
    parser.add_argument("--save-graph", action="count", default=0,
                        help="Write graph export to a new external exports/<snapshot>/graph.json.")
    parser.add_argument("--save-viewer", action="count", default=0,
                        help="Save an offline HTML viewer for architecture or a diff of two structural snapshots.")
    parser.add_argument("--save-reports", action="count", default=0,
                        help="Export INDEX.md and report.json after a successful read, deep or update.")
    args = parser.parse_args(argv)
    if args.save_viewer and (args.save_viewer > 1 or args.check or not args.request):
        raise Rejected()
    if args.save_graph and (args.save_graph > 1 or args.check or not args.request):
        raise Rejected()
    if (len(args.format or []) > 1 or args.save_reports > 1 or len(args.profile or []) > 1 or
            ((args.format or args.save_reports or args.profile) and (args.check or not args.request))):
        raise Rejected()
    if len(args.request or []) > 1 or len(args.output or []) > 1 or args.check > 1:
        raise Rejected()
    if args.inventory and (args.inventory > 1 or args.output or args.check):
        raise Rejected()
    if args.baseline and (args.baseline > 1 or args.check):
        raise Rejected()
    if args.recover and (args.recover > 1 or args.check):
        raise Rejected()
    if not args.root:
        raise Rejected("ROOT_REQUIRED", "Select one project directory.")
    if len(args.root) != 1:
        raise Rejected("AMBIGUOUS_ROOT", "Select only one project directory.")
    return args


def operand(suffix, invalid):
    if not suffix.startswith('"'):
        raise invalid
    try:
        text, end = json.JSONDecoder().raw_decode(suffix)
        text.encode("utf-8")
    except ValueError:
        raise invalid from None
    rest = suffix[end:]
    if not text.strip() or (rest and not rest[0].isspace()):
        raise invalid
    return text, rest.lstrip()


def graph_request(suffix, invalid):
    arity = {"search": 1, "neighbors": 1, "callers": 1, "path": 2, "export": 0}
    mode = "overview"
    terms = []
    if suffix and not suffix.startswith("--"):
        mode, *rest = suffix.split(maxsplit=1)
        if mode not in arity:
            raise invalid
        suffix = rest[0] if rest else ""
        for _ in range(arity[mode]):
            term, suffix = operand(suffix, invalid)
            terms.append(term)
    flag, maximum = ("--depth", 12) if mode == "path" else ("--limit", 100)
    size = 6 if mode == "path" else 30
    if suffix.startswith(flag) and mode != "export":
        parts = suffix.split(maxsplit=2)
        if (len(parts) < 2 or parts[0] != flag or not re.fullmatch("[1-9][0-9]{0,2}", parts[1])
                or int(parts[1]) > maximum):
            raise invalid
        size = int(parts[1])
        suffix = parts[2] if len(parts) > 2 else ""
    return dict(mode=mode, terms=terms, size=size), suffix


def parse_request(raw):
    if raw == "-":
        try:
            raw = sys.stdin.buffer.read(MAX_REQUEST + 1).decode("utf-8")
        except (UnicodeError, OSError):
            raise Rejected() from None
    if len(raw.encode("utf-8", errors="replace")) > MAX_REQUEST or not raw.strip():
        raise Rejected()
    raw = raw.strip()
    if raw in ALIASES:
        return ALIASES[raw], [], None
    prefix, *rest = raw.split(maxsplit=1)
    if prefix not in ("/read-codebase", "$read-codebase"):
        raise Rejected()
    action, *tail = (rest[0] if rest else "read").split(maxsplit=1)
    if action not in ACTIONS:
        raise Rejected()
    invalid = Rejected(operation=action)
    suffix = tail[0] if tail else ""
    text = None
    if action == "graph":
        text, suffix = graph_request(suffix, invalid)
    elif action in TEXT:
        text, suffix = operand(suffix, invalid)
        if action == "ask":
            budget = 16384
            if suffix.startswith("--budget"):
                parts = suffix.split(maxsplit=2)
                if (len(parts) < 2 or parts[0] != "--budget" or not re.fullmatch("[1-9][0-9]{2,4}", parts[1])
                        or not 512 <= int(parts[1]) <= 65536):
                    raise invalid
                budget = int(parts[1])
                suffix = parts[2] if len(parts) > 2 else ""
            text = (text, budget)
    ids = suffix.split()
    if action in TEXT or action in VIEWS:
        if ids:
            if len(ids) != 2 or ids[0] != "--at":
                raise invalid
            ids = ids[1:]
    elif len(ids) != {"show": 1, "diff": 2}.get(action, 0):
        raise invalid
    if any(not SNAPSHOT.fullmatch(i) or i == "S000" for i in ids):
        raise invalid
    return action, ids, text


def output_setting(explicit):
    if explicit:
        return explicit[0], "argument"
    if "READ_CODEBASE_HOME" in os.environ:
        return os.environ["READ_CODEBASE_HOME"], "environment"
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or Path.home() / "AppData/Local"
    elif sys.platform == "darwin":
        base = Path.home() / "Library/Application Support"
    else:
        base = os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share"
    if not Path(base).is_absolute():
        raise ValueError
    return str(Path(base) / "read-codebase"), "default"


def local_path(value):
    if not value.strip() or "\x00" in value:
        raise ValueError
    path = Path(value)
    if os.name == "nt":
        # Decline UNC, device paths, drive-relative paths, ADS and ambiguous names.
        if value.replace("/", "\\").startswith("\\\\") or (path.anchor and not path.is_absolute()):
            raise ValueError
        for part in path.parts:
            if part not in (path.anchor, "..") and (
                part.endswith((" ", ".")) or any(c in part for c in ':*?"<>|') or Path(part).is_reserved()
            ):
                raise ValueError
    return path.absolute()


def external_directory(raw):
    # Resolve the nearest existing ancestor strictly. Missing children are
    # allowed, but never treat a broken link or inaccessible path as missing.
    path = local_path(raw)
    pending = []
    while True:
        try:
            path.lstat()
            break
        except FileNotFoundError:
            if path.parent == path:
                raise
            pending.append(path.name)
            path = path.parent
    parent = path.resolve(strict=True)
    if not parent.is_dir():
        raise ValueError
    candidate = Path(os.path.normpath(parent.joinpath(*reversed(pending))))
    # A missing/../alias suffix can expose a previously unchecked link.
    if ".." in pending:
        return external_directory(str(candidate))
    return candidate


def project_root(args, action):
    try:
        root = local_path(args.root[0]).resolve(strict=True)
        if not root.is_dir():
            raise ValueError
    except (OSError, RuntimeError, ValueError):
        raise Rejected("INVALID_ROOT", "Expected an existing local project directory.", action) from None
    return root


def check_paths(args, action):
    root = project_root(args, action)
    try:
        raw, source = output_setting(args.output)
        output = external_directory(raw)
    except (OSError, RuntimeError, ValueError):
        raise Rejected("INVALID_OUTPUT", "Select a valid local data directory.", action) from None
    if output.is_relative_to(root):
        raise Rejected("UNSAFE_OUTPUT", "Choose a data directory outside the project.", action)
    return root, output, source


def dispatch(args):
    if args.recover:
        root, output, _ = check_paths(args, "recover")
        from baseline import recover
        return recover(root, output)
    if args.baseline:
        root, output, _ = check_paths(args, "baseline")
        from baseline import create
        return create(root, output)
    if args.inventory:
        from inventory import scan
        return scan(project_root(args, "inventory"))
    action, ids, options = parse_request(args.request[0])
    if args.save_viewer and (action not in {"architecture", "diff"} or
                             (action == "diff" and ids[0] == ids[1])):
        raise Rejected(operation=action)
    if args.save_graph and (action != "graph" or options["mode"] != "export"):
        raise Rejected(operation=action)
    if action == "graph" and options["mode"] == "export" and args.format == ["markdown"] and not args.save_graph:
        raise Rejected(operation=action)
    if args.save_reports and action not in {"read", "update", "deep"}:
        raise Rejected(operation=action)
    if args.profile and action not in {"read", "update"}:
        raise Rejected(operation=action)
    root, output, source = check_paths(args, action)
    if not args.check:
        if action in {"graph", "architecture", "frontend", "backend", "database", "events", "layers", "flow", "impact", "ask", "verify", "index"}:
            from graph_query import execute
            return execute(root, output, ids[0] if ids else None, options, args.save_graph,
                           action=action, save_viewer=args.save_viewer)
        if action in {"history", "show", "diff"}:
            from history import execute
            return execute(action, root, output, ids, save_viewer=args.save_viewer)
        if action not in {"read", "update", "deep", "quick", "status"}:
            raise Rejected("NOT_IMPLEMENTED", "This operation is not available yet.", action)
        from operations import execute
        structural = None if action == "update" and not args.profile else (action == "deep" or args.profile == ["structural"])
        return execute(action, root, output, args.save_reports, structural=structural)
    return dict(schema=1, operation="preflight", status="ok", diagnostics=[],
                data=dict(action=action, snapshots=ids, output_source=source, executed=False))


def main(argv):
    args = None
    try:
        args = options(argv)
        response = dispatch(args)
    except Rejected as exc:
        response = dict(schema=1, operation=exc.operation, status="error", data=None,
                        diagnostics=[dict(code=exc.code, message=str(exc))])
    if args and args.format == ["markdown"]:
        from reports import markdown
        sys.stdout.buffer.write(markdown(response).encode("utf-8"))
    else:
        print(json.dumps(response, separators=(",", ":")))
    return {"ok": 0, "partial": 2, "error": 1}[response["status"]]


if __name__ == "__main__":
    # -I excludes both cwd and the script folder. Trust only this installed package.
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    sys.exit(main(sys.argv[1:]))
