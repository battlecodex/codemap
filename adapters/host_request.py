"""Read a routed host invocation or its suffix from stdin. Never start a shell."""
from pathlib import Path
import sys

TRIGGER = "@TRIGGER@"


def main():
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import read_codebase as core

    raw = sys.stdin.buffer.read(core.MAX_REQUEST + 1)
    try:
        request = raw.decode("utf-8").strip() if len(raw) <= core.MAX_REQUEST else ""
    except UnicodeDecodeError:
        request = ""
    # Only the selected host's full trigger implies a default read. A missing
    # stream, foreign prefix or short alias must never start a snapshot.
    if request and request.split(maxsplit=1)[0] != TRIGGER:
        request = TRIGGER + " " + request
    return core.main([*sys.argv[1:], "--request", request])


if __name__ == "__main__":
    sys.exit(main())
