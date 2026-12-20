"""Offline P2.4 acceptance and negative controls. No installed Graphify needed."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from probe import compare, load_examples, parse


class ProbeTests(unittest.TestCase):
    def setUp(self):
        self.local, self.external = load_examples("directed")

    def test_reference_matches_without_any_import(self):
        before = deepcopy((self.local, self.external))
        report = compare(self.local, self.external)
        self.assertEqual(before, (self.local, self.external))
        self.assertEqual(report["mapped_nodes"], 10)
        self.assertEqual(report["matched"], {"calls": 3, "declares": 5, "imports": 2, "reexports": 1})
        self.assertEqual(report["held"], {"imports_from": 2, "re_exports": 1})
        self.assertEqual(report["imported"], 0)
        self.assertEqual(report["decision"], "DEFER")
        self.assertIn("no_source_hashes", report["blockers"])
        self.assertEqual(report["producer"], "0.9.131")
        self.assertNotEqual(report["artifact_digest"], report["graph_hash"])

    def test_default_has_no_trusted_direction(self):
        result = compare(*load_examples("default"))
        self.assertEqual(result["matched"], {})
        self.assertIn("undirected", result["blockers"])
        self.assertEqual(sum(result["held"].values()), 14)

    def test_inferred_stays_inferred_even_when_local_declaration_is_explicit(self):
        # Synthetic label mutation, distinct from the real producer samples.
        edge = next(e for e in self.external["links"] if e["relation"] == "contains")
        edge.update(confidence="INFERRED", confidence_score=0.7)
        report = compare(self.local, self.external)
        row, = [r for r in report["links"] if r["confidence"] == "INFERRED"]
        self.assertEqual(row["local_status"], "EXTRACTED")
        self.assertEqual(row["external_status"], "INFERRED")
        self.assertNotIn("RUNTIME_VERIFIED", json.dumps(report))
        self.assertEqual(report["imported"], 0)

    def test_external_extracted_never_promotes_local_call(self):
        rows = [r for r in compare(self.local, self.external)["links"] if r["relation"] == "calls"]
        self.assertTrue(all(r["local_status"] == "INFERRED" and r["confidence"] == "EXTRACTED"
                            and r["external_status"] == "INFERRED" for r in rows))

    def test_reject_schema_producer_direction_and_unknown_features(self):
        for patch in ({"graph": {}}, {"graph": {"schema_version": True, "graphify_version": "0.9.131"}},
                      {"graph": {"schema_version": 2, "graphify_version": "0.9.131"}},
                      {"graph": {"schema_version": 1, "graphify_version": "other"}},
                      {"directed": "true"}, {"multigraph": True}, {"hyperedges": [{}]}):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                compare(self.local, dict(self.external, **patch))

    def test_reject_missing_unsafe_or_ambiguous_provenance(self):
        for change in ({"source_file": "../store.py"}, {"source_file": "C:/private.py"},
                       {"source_file": ""}, {"source_location": "L0"}, {"source_location": "L500"},
                       {"source_location": None}, {"_origin": "unverified"},
                       {"id": self.external["nodes"][1]["id"]}):
            altered = deepcopy(self.external)
            altered["nodes"][0].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                compare(self.local, altered)
        duplicate = dict(self.external["nodes"][0], id="other")
        self.external["nodes"].append(duplicate)
        with self.assertRaises(ValueError):
            compare(self.local, self.external)

    def test_reject_dangling_links_bad_confidence_and_locations(self):
        for change in ({"target": "absent"}, {"confidence": "RUNTIME_VERIFIED"},
                       {"confidence": None}, {"source_file": "outside.py"},
                       {"source_location": "L200"}, {"also_seen": [{}]}):
            altered = deepcopy(self.external)
            altered["links"][0].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                compare(self.local, altered)

    def test_wrong_direction_wrong_site_and_unsupported_relations_held(self):
        for change in ("reverse", "site", "kind"):
            altered = deepcopy(self.external)
            link = altered["links"][0]
            if change == "reverse":
                link["source"], link["target"] = link["target"], link["source"]
            elif change == "site":
                link["source_location"] = "L3"
                for observation in link.get("also_seen", []):
                    observation["source_location"] = "L3"
            else:
                link["relation"] = "suggests"
            result = compare(self.local, altered)
            self.assertEqual(sum(result["matched"].values()), 10)
            self.assertEqual(result["imported"], 0)

    def test_conflicting_secondary_evidence_is_rejected(self):
        link = next(e for e in self.external["links"] if e.get("also_seen"))
        link["also_seen"][0]["source_location"] = "L3"
        with self.assertRaisesRegex(ValueError, "conflicting_observation"):
            compare(self.local, self.external)

    def test_duplicate_links_never_inflate_coverage(self):
        self.external["links"].append(deepcopy(self.external["links"][0]))
        report = compare(self.local, self.external)
        self.assertEqual(sum(report["matched"].values()), 11)
        self.assertEqual(report["links"][-1]["reason"], "duplicate")
        self.assertEqual(report["imported"], 0)

    def test_reject_tampered_internal_graph_and_invalid_json(self):
        self.local["graph"]["edges"].pop()
        with self.assertRaises(ValueError):
            compare(self.local, self.external)
        for raw in (b'{"graph":{},"graph":{}}', b'{"value":NaN}', b'not json'):
            with self.assertRaises(ValueError):
                parse(raw)


if __name__ == "__main__":
    unittest.main()
