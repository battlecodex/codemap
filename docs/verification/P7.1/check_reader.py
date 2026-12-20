"""Extra reader checks outside routine discovery. No timings represent a benchmark."""
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tests"))
from test_benchmark_fixture import ReaderFixture


class LargerFixtures(ReaderFixture):
    def test_shared(self):
        self.check_reader("typescript", size=1000, shapes=("shared",))

    def test_deep(self):
        self.check_reader("python", size=1000, shapes=("deep",))

    def test_inventory(self):
        self.check_reader("python", size=10000, shapes=("dense",), profile="inventory")


if __name__ == "__main__":
    unittest.main(verbosity=2)
