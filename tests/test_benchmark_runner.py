"""P7.2 benchmark contracts. Use only the tiny generated input in routine discovery."""
from pathlib import Path
import unittest

import benchmark_runner as runner


class BenchmarkRunnerTests(unittest.TestCase):
    def test_mutations(self):
        for n in (100, 1000, 10000):
            plan = runner.edits(n)
            self.assertEqual(list(plan), ["leaf", "percent", "hub", "global"])
            self.assertEqual(len(plan["percent"]), n // 100)
            self.assertEqual(plan["leaf"], [f"m{n - 1:05d}.ts"])
            self.assertEqual(plan["hub"], ["m00000.ts"])
            self.assertEqual(plan["global"], ["tsconfig.json"])
            flat = sum(plan.values(), [])
            self.assertEqual(len(flat), len(set(flat)))

    def test_reject_different_graph_and_bad_cache(self):
        with self.assertRaises(AssertionError):
            runner.require_equal({"graph": "a"}, {"graph": "b"}, "independent full read")
        with self.assertRaises(AssertionError):
            runner.validate_mode("noop", 100, "full", 100, 0, None)
        with self.assertRaises(AssertionError):
            runner.validate_mode("global", 100, "full", 100, 0, "CACHE_INVALID")

    def test_real_timeline(self):
        report = runner.run(100)
        rows = {r["case"]: r for r in report["results"]}
        self.assertEqual(list(rows), ["cold", "reread", "noop", "leaf", "percent", "hub",
                                      "global", "diff", "show"])
        self.assertEqual(rows["noop"]["parsed"], 0)
        self.assertEqual(rows["noop"]["graph_objects"], 1)
        self.assertEqual(rows["hub"]["parsed"], 1)
        self.assertGreaterEqual(rows["hub"]["affected"], 72)
        self.assertEqual(rows["global"]["reason"], "GLOBAL_CHANGE")
        self.assertEqual(rows["diff"]["modified"], 3)
        self.assertEqual(rows["show"]["snapshot"], "S001")
        self.assertTrue(all(r["wall_ms"] > 0 for r in rows.values()))
        self.assertTrue(all(r["matches_full"] for r in list(rows.values())[1:7]))
        self.assertNotIn(str(Path.cwd()), str(report))
