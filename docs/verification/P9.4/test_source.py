"""Negative controls for publication checks, using invented data only."""
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_source as source


class SourceTests(unittest.TestCase):
    def test_detect_secrets_and_paths_without_logging_values(self):
        samples = ["ghp_" + "a" * 32, "sk-" + "x" * 25, "https://" + "user:value@example.invalid/",
                   "-----BEGIN " + "PRIVATE KEY-----", "api_key=" + "z" * 20, "token=" + "a" * 14,
                   "C:" + "/" + "Users/person/project", "/" + "home/person/files", "C:" + r"\private\demo",
                   chr(92) * 2 + r"server\share\project", "secret" + "\0"]
        for value in samples:
            with self.assertRaises(ValueError) as error:
                source.inspect_text(value)
            self.assertNotIn(value, str(error.exception))

    def test_exact_fixture_marker_does_not_allow_suffix(self):
        name = "tests/frontend_fixture.py"
        text = "token=" + "PRIVATE_SENTINEL"
        source.inspect_text(text, name)
        for body, path in [(text, "README.md"), (text + "_extra", name)]:
            with self.assertRaises(ValueError):
                source.inspect_text(body, path)

    def test_manifest_and_index(self):
        with TemporaryDirectory(dir=source.ROOT, prefix="P94-clean-") as tmp:
            base = Path(tmp)
            (base / ".example-data").mkdir()
            (base / ".example-data" / "private").write_text("excluded")
            (base / ".git").mkdir()
            listing = base / source.LIST
            listing.parent.mkdir(parents=True)
            research = base / source.EXPORTS
            (research.parent / "example").mkdir(parents=True)
            exports = []
            for i in range(3):
                f = research.parent / "example" / f"{i}.json"
                f.write_bytes(b"{}")
                exports.append(source.sha256(f.read_bytes()).hexdigest() + "  " + f.name)
            research.write_text("\n".join(exports))
            (listing.parent / "screenshots.sha256").write_bytes(b"")
            listing.write_text("\n".join(sorted([source.EXPORTS, source.LIST,
                                                 "docs/verification/P9.4/screenshots.sha256"])))
            names = source.inventory(base)
            self.assertEqual(len(names), 6)
            index = b"\0".join(x.encode() for x in names) + b"\0"
            with patch.object(source.subprocess, "check_output", return_value=index) as git:
                with patch("builtins.print"):
                    source.check(base, tracked=True)
                git.return_value += b".example-data/private\0"
                with self.assertRaisesRegex(ValueError, "Git index"):
                    source.check(base, tracked=True)
            (base / "unreviewed.md").write_text("unreviewed")
            with self.assertRaisesRegex(ValueError, "unreviewed"):
                source.check(base)
            f.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "changed research"):
                source.check(base)


if __name__ == "__main__":
    unittest.main()
