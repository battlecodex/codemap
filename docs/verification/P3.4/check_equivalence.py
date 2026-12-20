"""Run the complete matrix and reproduce a public, deterministic result table."""
import argparse
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "tests"))
from test_equivalence import EquivalenceTests


class Results(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.records = []

    def addSuccess(self, test):
        self.records.extend(test.records)
        super().addSuccess(test)


def render(records):
    lines = [
        "# P3.4 · Update dan read independen",
        "",
        "Setiap baris yang lulus memiliki inventaris, profil, graph, bukti, unresolved, siklus, cakupan "
        "dan hash yang sama dengan read dari indeks kosong. Jumlah di bawah berasal dari sisi update. "
        "Pada profil inventory, hitungan ekstraksi merujuk pada entri inventaris.",
        "",
        "| Kasus | Profil | Mode | Alasan full | File | Ekstraksi | Cache | Simpul | Relasi | Bukti | Unresolved | Siklus |",
        "|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    # Keep the inventory ↔ structural transitions in their original scan order.
    def group(row):
        prefix = row["case"].split()[0]
        return "inventory" if prefix == "structural" else prefix

    for row in sorted(records, key=group):
        columns = ("case", "profile", "mode", "fallback", "files", "parsed", "reused", "nodes", "edges",
                   "evidence", "unresolved", "cycles")
        lines.append("| " + " | ".join(str(row[k]) if row[k] is not None else "—" for k in columns) + " |")
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save-example", action="store_true", help="Create the result table once.")
    args = parser.parse_args()
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(EquivalenceTests)
    result = unittest.TextTestRunner(resultclass=Results, verbosity=2).run(suite)
    if not result.wasSuccessful() or result.skipped or not result.records:
        raise SystemExit("Incomplete matrix. Install both pinned parsers in the skill environment.")
    expected = render(result.records)
    path = HERE / "matrix.md"
    if args.save_example:
        with path.open("x", encoding="utf-8", newline="\n") as handle:
            handle.write(expected)
    if expected != path.read_text(encoding="utf-8"):
        raise SystemExit("Recorded case table differs. Review results before replacing the table.")
    print(len(result.records), "independent comparisons")
    for mode in ("full", "incremental", "reuse"):
        print(mode, sum(row["mode"] == mode for row in result.records))


if __name__ == "__main__":
    main()
