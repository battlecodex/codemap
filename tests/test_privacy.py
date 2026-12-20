"""P7.4. All mutations are confined to newly created synthetic fixtures."""
import unittest

import privacy_fixture as audit


class PrivacyTests(unittest.TestCase):
    def test_offline_policy_has_positive_controls(self):
        audit.check_policy()

    def test_marker_check_detects_bytes_and_escaped_json(self):
        with self.assertRaises(AssertionError):
            audit.clean(audit.MARK.encode())
        with self.assertRaises(AssertionError):
            audit.clean(b'"\\u0050' + audit.MARK[1:].encode() + b'"')
        audit.clean(b'{"ok":true}')

    def test_relation_scoring_detects_errors(self):
        score = audit.score({("a", "b"), ("a", "c")}, {("a", "c"), ("x", "y")})
        self.assertEqual(score, dict(tp=1, fp=1, fn=1, precision=0.5, recall=0.5))

    def test_target_boundary(self):
        audit.boundary()

    def test_corrupt_inputs_and_recovery(self):
        audit.recovery()

    def test_privacy_with_exports(self):
        audit.timeline()
