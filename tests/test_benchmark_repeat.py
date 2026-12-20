"""P7.3 benchmark validation on disposable, synthetic inputs."""
from pathlib import Path
import runpy
import sys
import unittest

import benchmark_repeat as repeat


class RepeatTests(unittest.TestCase):
    def test_incomplete_or_duplicate_rounds(self):
        self.assertRaises(ValueError, repeat.summarize, [])
        self.assertRaises(ValueError, repeat.summarize, [{"size": 100, "iteration": 1}] * 15)

    def test_distribution(self):
        self.assertEqual(repeat.distribution([9, 4, 7, 3, 1]), {"median": 4, "min": 1, "max": 9})

    def test_reject_counter_and_graph_drift(self):
        here = Path(__file__).resolve().parents[1] / "docs/verification"
        check = runpy.run_path(str(here / "P7.3/check_results.py"))
        report = check["read"](here / "P7.3/shared-100-1.json")
        ref = check["read"](here / "P7.2/shared-100.json")
        validate = check["validate_round"]
        validate(report, 100, 1, ref)
        row = report["results"][3]
        peak = row["peak_bytes"]
        row["peak_bytes"] = 0
        self.assertRaises(AssertionError, validate, report, 100, 1, ref)
        row["peak_bytes"] = peak
        row["identity"]["graph_hash"] = "0" * 64
        self.assertRaises(AssertionError, validate, report, 100, 1, ref)

    @unittest.skipUnless(sys.platform == "win32", "Windows process counters")
    def test_history_growth(self):
        rows = repeat.growth(2)
        self.assertEqual([r["snapshot"] for r in rows], ["S001", "S002", "S003"])
        self.assertGreater(rows[-1]["metadata_bytes"], rows[0]["metadata_bytes"])
        self.assertEqual(rows[-1]["graph_objects"], 1)
        self.assertEqual(rows[-1]["parsed"], 0)
        self.assertEqual(rows[-1]["identity"], rows[0]["identity"])
        for row in rows:
            for key in ("peak_bytes", "read_bytes", "context_bytes"):
                self.assertGreater(row[key], 0)
