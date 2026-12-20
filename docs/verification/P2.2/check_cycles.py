"""Cross-check local cycle groups against reachability on deterministic graphs."""
from pathlib import Path
import random
import sys
from time import monotonic

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "skills/read-codebase/scripts"))
from resolver import cycle_groups


def expected_groups(graph):
    reach = {node: set(neighbors) for node, neighbors in graph.items()}
    for intermediate in graph:
        for source in graph:
            if intermediate in reach[source]:
                reach[source].update(reach[intermediate])
    groups = {tuple(j for j in graph if j in reach[i] and i in reach[j])
              for i in graph if i in reach[i]}
    return [list(group) for group in sorted(groups)]


if __name__ == "__main__":
    start = monotonic()
    rng = random.Random(22)
    for size in range(1, 21):
        for _ in range(50):
            graph = {i: {j for j in range(size) if rng.random() < 0.13} for i in range(size)}
            assert cycle_groups(graph) == expected_groups(graph)
    size = 10000
    ring = {i: {(i + 1) % size} for i in range(size)}
    assert cycle_groups(ring) == [list(range(size))]
    print("PASS 1000 graphs and one 10000-module ring", round(monotonic() - start, 3), "s")
