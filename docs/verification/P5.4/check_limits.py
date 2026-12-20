"""Stress only the in-memory matching and preview stages with synthetic data."""
from pathlib import Path
import sys
from time import monotonic

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "skills/read-codebase/scripts"))
from events import match, markdown_lines

N = 5000


def records(kind):
    return [dict(kind=kind, provider="broker", operation=kind, namespace="broker", topic="same",
                 queue="q", source=str(i), site=str(i), evidence=[str(i)], status="EXTRACTED")
            for i in range(N)]


def check():
    pub, sub = records("publish"), records("consumer")
    start = monotonic()
    pairs, errors = match(pub + sub)
    assert not pairs and len(errors) == N and all(e["reason"] == "ambiguous_consumer" for e in errors)
    print("Shared topic,", len(errors), "unresolved in", round(monotonic() - start, 4), "s")

    for i in range(N):
        pub[i]["topic"] = sub[i]["topic"] = str(i)
    start = monotonic()
    pairs, errors = match(pub + sub)
    assert not errors and len(pairs) == N
    assert all(link["consumer"] == link["publisher"] + N for link in pairs)
    print("Distinct topics,", len(pairs), "links in", round(monotonic() - start, 4), "s")
    data = dict(facts=pub + sub, candidates=pairs, unresolved=errors, snapshot="S001", active="S001",
                lane="local", current_lane="local", limitations=[],
                nodes=[dict(id=str(i), name="worker") for i in range(N)],
                evidence=[dict(id=str(i), path="worker.py", lines=[i+1, i+1]) for i in range(N)])
    preview = markdown_lines(data, str)
    assert len([s for s in preview if s.startswith("| ")]) == 51  # header plus 50 facts
    assert len([s for s in preview if s.startswith("- INFERRED")]) == 50
    print("PASS preview 50 of 10000 facts and 50 of 5000 links")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable Python assertions")
    check()
