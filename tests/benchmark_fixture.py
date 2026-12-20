"""Deterministic benchmark inputs. Generate only in a new, disposable directory."""
import argparse
from collections import Counter
from dataclasses import asdict, dataclass
from hashlib import sha256
import json
from pathlib import Path

SIZES = (100, 1000, 10000)
EXTENSIONS = {"python": "py", "typescript": "ts"}
# Each variant changes one parameter relative to baseline.
# (imports per importing file, longest import path in edges, percent importing the shared root)
SHAPES = {"baseline": (2, 4, 0), "sparse": (1, 4, 0), "dense": (6, 4, 0),
          "deep": (2, 32, 0), "shared": (2, 4, 80)}
DEFAULT_SEED = 71


@dataclass(frozen=True)
class Spec:
    size: int
    shape: str = "baseline"
    seed: int = DEFAULT_SEED
    language: str = "python"

    def __post_init__(self):
        if type(self.size) is not int or self.size not in SIZES:
            raise ValueError("Unsupported fixture size")
        if type(self.seed) is not int or not 0 <= self.seed < 2**32:
            raise ValueError("Seed must be an unsigned 32-bit integer")
        if self.shape not in SHAPES or self.language not in EXTENSIONS:
            raise ValueError("Unsupported shape or language")


def filename(spec, i):
    return f"m{i:05d}.{EXTENSIONS[spec.language]}"


def plan(spec):
    """Yield one sorted tuple of distinct target IDs per source in topological order."""
    width, depth, share = SHAPES[spec.shape]
    roots = spec.size // 10
    for i in range(roots):
        yield i, ()

    # A primary edge to the previous layer fixes the exact longest path.
    # Reserve root 0 exclusively for the controlled shared-module experiment.
    previous, start = 1, roots
    for level in range(1, depth + 1):
        stop = roots + (spec.size - roots) * level // depth
        offset = (spec.seed + level) % (start - previous)
        for i in range(start, stop):
            primary = previous + (i - start + offset) % (start - previous)
            targets = {primary}
            if ((i - roots) * share + spec.seed) % 100 < share:
                targets.add(0)
            # Hash each source independently so the recipe is stable across processes.
            bits = sha256(f"{spec.seed}/{i}".encode("ascii")).digest()
            for slot in range(len(targets), width):
                word = bits[slot * 4:slot * 4 + 4]
                target = 1 + int.from_bytes(word, "big") % (start - 1)
                while target in targets:
                    target = 1 + target % (start - 1)
                targets.add(target)
            yield i, tuple(sorted(targets))
        previous, start = start, stop


def source(spec, i, targets):
    """Render one function per module with one direct call per import."""
    calls = [f"f{j:05d}()" for j in targets]
    expr = " + ".join([str(i), *calls])
    if spec.language == "python":
        lines = [f"from m{j:05d} import f{j:05d}" for j in targets]
        lines += [f"def f{i:05d}():", f"    return {expr}"]
    else:
        lines = [f'import {{ f{j:05d} }} from "./m{j:05d}";' for j in targets]
        lines.append(f"export function f{i:05d}() {{ return {expr}; }}")
    return ("\n".join(lines) + "\n").encode("ascii")


def generate(target, spec):
    """Return metadata separately. No manifests, caches or temporary files in the input."""
    target = Path(target)
    target.mkdir(mode=0o700, exist_ok=False)
    content, graph = sha256(), sha256()
    depth, incoming = [], Counter()
    total = 0
    for i, targets in plan(spec):
        path = filename(spec, i)
        body = source(spec, i, targets)
        with (target / path).open("xb") as handle:
            handle.write(body)
        total += len(body)
        content.update(path.encode("ascii") + b"\0" + sha256(body).digest())
        graph.update(f"{i}:{','.join(map(str, targets))}\n".encode("ascii"))
        depth.append(max((depth[j] + 1 for j in targets), default=0))
        incoming.update(targets)
    return dict(schema=1, **asdict(spec), bytes=total, imports=incoming.total(), depth=max(depth),
                shared_users=incoming[0], max_users=max(incoming.values()),
                hub=filename(spec, 0) if incoming[0] else None, leaf=filename(spec, spec.size - 1),
                files_sha256=content.hexdigest(), graph_sha256=graph.hexdigest())


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--target", type=Path, required=True, help="New directory under an existing parent")
    parser.add_argument("--size", type=int, choices=SIZES, required=True)
    parser.add_argument("--shape", choices=SHAPES, default="baseline")
    parser.add_argument("--language", choices=EXTENSIONS, default="python")
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    args = parser.parse_args()
    try:
        spec = Spec(args.size, args.shape, args.seed, args.language)
        result = generate(args.target, spec)
    except ValueError as exc:
        parser.error(str(exc))
    except FileExistsError:
        parser.error("Destination already exists. Choose a new fixture directory.")
    except OSError:
        parser.error("Fixture creation failed. Check the parent and any incomplete output.")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
