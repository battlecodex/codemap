"""Replay the P7.1 matrix on disk, without executing any generated source."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
from time import monotonic

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "tests"))
import benchmark_fixture as fixture

IMPORTS = {
    "python": re.compile(rb"from m([0-9]{5}) import f\1"),
    "typescript": re.compile(rb'import \{ f([0-9]{5}) \} from "\./m\1";'),
}
CALL = re.compile(rb"f([0-9]{5})\(\)")


def check_pair(folder, spec):
    left, right = folder / "first", folder / "second"
    row = fixture.generate(left, spec)
    assert fixture.generate(right, spec) == row
    paths = sorted(p.name for p in left.iterdir())
    assert len(paths) == spec.size and paths == sorted(p.name for p in right.iterdir())

    # Rebuild the topology from written bytes, independently of plan() and source().
    content, graph = sha256(), sha256()
    depths, uses = [], Counter()
    size = 0
    for i, name in enumerate(paths):
        assert name == f"m{i:05d}." + ("py" if spec.language == "python" else "ts")
        body = (left / name).read_bytes()
        assert body == (right / name).read_bytes() and b"\r" not in body
        size += len(body)
        content.update(name.encode() + b"\0" + sha256(body).digest())
        targets = [int(m[1]) for line in body.splitlines() if (m := IMPORTS[spec.language].fullmatch(line))]
        assert [int(j) for j in CALL.findall(body)] == [i, *targets]
        assert sorted(set(targets)) == targets and all(j < i for j in targets)
        depths.append(max((depths[j] + 1 for j in targets), default=0))
        uses.update(targets)
        graph.update(f"{i}:{','.join(map(str, targets))}\n".encode())
    assert content.hexdigest() == row["files_sha256"] and size == row["bytes"]
    assert graph.hexdigest() == row["graph_sha256"]
    assert max(depths) == row["depth"] and uses.total() == row["imports"]
    assert uses[0] == row["shared_users"] and max(uses.values()) == row["max_users"]
    assert uses[spec.size - 1] == 0
    return row


def run(save):
    start = monotonic()
    rows = []
    for size in fixture.SIZES:
        for shape in fixture.SHAPES:
            for language in fixture.EXTENSIONS:
                spec = fixture.Spec(size, shape, seed=71, language=language)
                with TemporaryDirectory(dir=ROOT, prefix="p71-") as tmp:
                    rows.append(check_pair(Path(tmp), spec))
            assert rows[-2]["graph_sha256"] == rows[-1]["graph_sha256"]
            print("PASS", size, shape, "both languages", round(monotonic() - start, 2), "s", flush=True)
    assert len(rows) == 30
    expected = HERE / "matrix.json"
    if save:
        expected.write_bytes((json.dumps(rows, indent=2, sort_keys=True) + "\n").encode())
    assert json.loads(expected.read_bytes()) == rows
    print("PASS", len(rows), "pairs,", sum(r["size"] * 2 for r in rows), "written files")


if __name__ == "__main__":
    if not __debug__ or sys.argv[1:] not in ([], ["--save-example"]):
        raise SystemExit("Enable assertions. Optional flag: --save-example")
    run(bool(sys.argv[1:]))
