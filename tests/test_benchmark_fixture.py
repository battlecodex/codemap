"""Generator invariants and integration with the installed structural reader."""
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

import benchmark_fixture as fixture
from test_operations import state
from test_structural import ROOT, SKILL, TS


class ReaderFixture(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory(prefix="benchmark Ω ", dir=ROOT)
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)

    def check_reader(self, language, size=100, shapes=fixture.SHAPES, profile="structural"):
        for shape in shapes:
            with self.subTest(shape=shape):
                spec = fixture.Spec(size, shape, language=language)
                root = self.base / shape
                fixture.generate(root, spec)
                before = state(root)
                cmd = [sys.executable, "-I", "-B", SKILL / "scripts/read_codebase.py",
                       "--root", root, "--output", self.base / "index", "--profile", profile,
                       "--request", "/read"]
                result = subprocess.run(cmd, capture_output=True, cwd=self.base, timeout=300, check=True)
                self.assertEqual(before, state(root))
                data = json.loads(result.stdout)["data"]
                self.assertEqual(data["coverage"]["parsed"], size)
                # Fail on the first mismatching path instead of diffing thousands of hashes.
                remaining = {p.name: info[0].hex() for p, info in before.items()}
                for row in data["manifest"]["files"]:
                    self.assertEqual(row["hash"], remaining.pop(row["path"], None), row["path"])
                self.assertEqual(len(remaining), 0)
                if profile == "inventory":
                    continue
                self.assertEqual(data["analysis"]["parsed"], size)
                graph = data["graph"]
                self.assertFalse(graph["unresolved"])
                self.assertFalse(graph["cycles"])
                nodes = {n["id"]: n for n in graph["nodes"]}
                self.assertEqual(len(nodes), size * 2)
                actual = Counter()
                for edge in graph["edges"]:
                    a, b = (nodes[edge[key]] for key in ("source", "target"))
                    actual[edge["kind"], a["module"], a["name"], b["module"], b["name"]] += 1
                expected = Counter()
                for i, links in fixture.plan(spec):
                    path, name = fixture.filename(spec, i), f"f{i:05d}"
                    expected["declares", path, path, path, name] += 1
                    for j in links:
                        target, callee = fixture.filename(spec, j), f"f{j:05d}"
                        expected["imports", path, path, target, callee] += 1
                        expected["calls", path, name, target, callee] += 1
                self.assertEqual(expected, actual)


class BenchmarkTests(ReaderFixture):
    def test_published_digests_without_disk_corpus(self):
        path = ROOT / "docs/verification/P7.1/matrix.json"
        rows = json.loads(path.read_bytes())
        expected = {(n, shape, lang) for n in fixture.SIZES for shape in fixture.SHAPES
                    for lang in fixture.EXTENSIONS}
        self.assertEqual(len(rows), len(expected))
        for row in rows:
            key = row["size"], row["shape"], row["language"]
            expected.remove(key)
            with self.subTest(config=key):
                self.assertEqual((row["schema"], row["seed"]), (1, 71))
                spec = fixture.Spec(row["size"], row["shape"], row["seed"], row["language"])
                content, graph = hashlib.sha256(), hashlib.sha256()
                total = 0
                for i, links in fixture.plan(spec):
                    source = fixture.source(spec, i, links)
                    total += len(source)
                    content.update(fixture.filename(spec, i).encode() + b"\0" + hashlib.sha256(source).digest())
                    graph.update(f"{i}:{','.join(map(str, links))}\n".encode())
                self.assertEqual(total, row["bytes"])
                self.assertEqual(content.hexdigest(), row["files_sha256"])
                self.assertEqual(graph.hexdigest(), row["graph_sha256"])

    def test_all_sizes_shapes_and_exact_depth(self):
        expected = {"sparse": (1, 4, 0), "baseline": (2, 4, 0), "dense": (6, 4, 0),
                    "deep": (2, 32, 0), "shared": (2, 4, 80)}
        for size in (100, 1000, 10000):
            for shape, (width, depth, share) in expected.items():
                with self.subTest(size=size, shape=shape):
                    spec = fixture.Spec(size, shape)
                    depths, incoming = [], Counter()
                    for i, links in fixture.plan(spec):
                        self.assertEqual(i, len(depths))
                        self.assertEqual(len(links), 0 if i < size // 10 else width)
                        self.assertEqual(len(set(links)), len(links))
                        self.assertTrue(all(0 <= j < i for j in links))
                        depths.append(max((depths[j] + 1 for j in links), default=0))
                        incoming.update(links)
                    self.assertEqual(len(depths), size)
                    self.assertEqual(max(depths), depth)
                    self.assertEqual(incoming[0], size * 9 // 10 * share // 100)
                    self.assertEqual(incoming[size - 1], 0)
                    if share:
                        self.assertEqual(incoming[0], max(incoming.values()))

    def test_seed_controls_topology_without_changing_size(self):
        a, b = (fixture.Spec(100, "baseline", seed=s) for s in (0, 2**32 - 1))
        self.assertNotEqual(list(fixture.plan(a)), list(fixture.plan(b)))
        left = fixture.generate(self.base / "first", a)
        right = fixture.generate(self.base / "second", b)
        for key in ("files_sha256", "graph_sha256"):
            self.assertNotEqual(left[key], right[key])
        self.assertEqual(left["imports"], right["imports"])

    def test_same_bytes_across_directories_and_hash_seeds(self):
        outputs, inputs = [], []
        for seed in ("1", "987"):
            dest = self.base / seed
            run = subprocess.run([sys.executable, "-B", "-S", fixture.__file__, "--target", dest,
                                  "--size", "100", "--shape", "shared", "--language", "typescript", "--seed", "71"],
                                 capture_output=True, check=True, env=dict(os.environ, PYTHONHASHSEED=seed),
                                 cwd=self.base, timeout=30)
            self.assertFalse(run.stderr)
            outputs.append(json.loads(run.stdout))
            inputs.append({p.name: p.read_bytes() for p in dest.iterdir()})
        self.assertEqual(outputs[0], outputs[1])
        self.assertEqual(inputs[0], inputs[1])
        self.assertEqual(len(inputs[0]), 100)
        self.assertEqual(len(set(inputs[0].values())), 100)
        self.assertTrue(all(p.endswith(".ts") and b"\r" not in v for p, v in inputs[0].items()))
        self.assertEqual(outputs[0]["bytes"], sum(map(len, inputs[0].values())))
        self.assertNotIn(str(self.base), str(outputs))

    def test_reject_bad_config_and_existing_target(self):
        for args in (dict(size=101), dict(size=True), dict(seed=-1), dict(seed=2**32),
                     dict(seed=True), dict(language="other"), dict(shape="other")):
            with self.assertRaises(ValueError):
                fixture.Spec(**{"size": 100, **args})
        (self.base / "m00000.py").write_bytes(b"existing")
        original = state(self.base)
        with self.assertRaises(FileExistsError):
            fixture.generate(self.base, fixture.Spec(100))
        run = subprocess.run([sys.executable, "-I", "-B", fixture.__file__, "--target", self.base,
                              "--size", "100"], capture_output=True, timeout=30)
        self.assertNotEqual(run.returncode, 0)
        self.assertNotIn(b"Traceback", run.stderr)
        self.assertEqual(state(self.base), original)

    def test_independent_hash_and_mutation_anchors(self):
        root = self.base / "data"
        meta = fixture.generate(root, fixture.Spec(100, "shared"))
        content = hashlib.sha256()
        for path in sorted(root.iterdir()):
            content.update(path.name.encode() + b"\0" + hashlib.sha256(path.read_bytes()).digest())
        self.assertEqual(content.hexdigest(), meta["files_sha256"])
        self.assertEqual(meta["shared_users"], 72)
        self.assertEqual(meta["hub"], "m00000.py")
        self.assertEqual(meta["leaf"], "m00099.py")
        self.assertEqual(meta["imports"], 180)
        self.assertEqual(meta["depth"], 4)

    def test_python_reader(self):
        self.check_reader("python")

    @unittest.skipUnless(TS, "needs TypeScript grammar")
    def test_typescript_reader(self):
        self.check_reader("typescript")
