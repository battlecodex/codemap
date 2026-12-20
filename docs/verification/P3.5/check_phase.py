"""P3 history gate. Requires both pinned parsers and Git. No skipped cases."""
import ast
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "skills/read-codebase/scripts")]
import baseline
import history
from structure import Structure
from ticket_fixture import ticket_sources
from test_equivalence import EquivalenceTests
from test_history import HistoryTests
from test_resilience import ResilienceTests


class TicketChecks(unittest.TestCase):
    def test_h01_to_h04(self):
        # Guard known fixture markers, not a general HTTP or runtime extractor.
        for stage in ("A", "B", "C"):
            sources = ticket_sources(stage)
            for path in ("web/Board.tsx", "web/client.ts", "service/app.py"):
                self.assertEqual(sources[path], ticket_sources("A")[path])
            tree = ast.parse(sources["service/routes.py"])
            router, = [n for n in tree.body if isinstance(n, ast.Assign) and
                       any(isinstance(t, ast.Name) and t.id == "router" for t in n.targets)]
            handler, = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "list_tickets"]
            self.assertEqual(ast.unparse(router.value), "APIRouter(prefix='/tickets')")
            self.assertEqual([ast.unparse(d) for d in handler.decorator_list], ["router.get('')"])
            self.assertEqual(ast.unparse(handler.args), "user=Depends(require_user)")
            self.assertEqual(ast.unparse(handler.body[-1]), "return {'items': visible}")
        subprocess.run([sys.executable, "-I", "-B", str(HERE.parent / "P3.3/check_timeline.py")],
                       check=True, timeout=240)

    def test_h07_same_source_different_resolver(self):
        with TemporaryDirectory(dir=ROOT, prefix="p35-profile-") as tmp:
            root, output = Path(tmp) / "tickets", Path(tmp) / "external"
            for name, text in ticket_sources("A").items():
                path = root / name
                path.parent.mkdir(exist_ok=True, parents=True)
                path.write_bytes(text.encode())
            first = baseline.create(root, output, requested="read", structural=True)
            self.assertEqual(first["status"], "ok")
            original = Structure.profile

            def changed(*args):
                value = original(*args)
                value["resolver"]["version"] = "fixture-next"
                return value

            with patch.object(Structure, "profile", changed):
                second = baseline.create(root, output, requested="update", structural=None)
            self.assertEqual(second["status"], "ok")
            run = second["data"]["run"]
            self.assertEqual((run["actual"], run["reason"], run["metrics"]["parsed"]),
                             ("full", "PROFILE_CHANGED", 5))
            self.assertEqual(first["data"]["manifest"]["files"], second["data"]["manifest"]["files"])
            diff = history.execute("diff", root, output, ["S001", "S002"])
            self.assertEqual(diff["status"], "partial")
            self.assertEqual(diff["data"]["reasons"], ["RESOLVER_CHANGED"])
            self.assertEqual(diff["data"]["files"], [])
            self.assertIsNone(diff["data"]["architecture"])


def main():
    suite = unittest.TestSuite()
    suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(TicketChecks))
    # Includes H07, H08, H09, H10, twin roots, storage, cache, contention and scan races.
    suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(ResilienceTests))
    for case, names in (
        (EquivalenceTests, ("same_size_mtime", "move_delete_recreate", "alias_and_reexport",
                            "ignore_scope", "revert", "missing_then_cycle")),
        (HistoryTests, ("historical_views_after_deletion_and_failed_attempt", "scope_change_limited_no_false_deletion",
                        "endpoint_diff_reverse_and_reverting")),
    ):
        suite.addTests(case("test_" + name) for name in names)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    if not result.wasSuccessful() or result.skipped:
        raise SystemExit("Incomplete P3 history matrix. Inspect failures and skipped prerequisites.")
    print("PASS H01-H12 for P3 snapshot and static graph scope")


if __name__ == "__main__":
    main()
