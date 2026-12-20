"""P2.2. Exercise the installed helper with synthetic, non-executed modules."""
import unittest

from test_structural import StructuralFixture, TS


class ResolutionTests(StructuralFixture):
    def resolve(self):
        data = self.read()["data"]
        self.assertEqual(data["manifest"]["profile"]["resolver"]["version"], "local-1")
        graph, self.proofs = self.check_graph(data)
        self.nodes = {n["id"]: n for n in graph["nodes"]}
        self.bindings = {(self.nodes[b["source"]]["module"], b["alias"]): b for b in graph["imports"]}
        self.assertNotIn("resolution_pending", [u["reason"] for u in graph["unresolved"]])
        for cycle in graph["cycles"]:
            self.assertTrue(all(self.nodes[i]["kind"] == "module" for i in cycle))
        return graph

    def resolved_target(self, path, alias):
        node = self.nodes[self.bindings[path, alias]["target"]]
        return node["module"], node["name"]

    def test_python_relative_reexport_duplicate_alias_and_scopes(self):
        self.put("app/db/core.py", "def load(): pass\n")
        self.put("app/db/__init__.py", "from .core import load as fetch\n__all__ = ['fetch']\n")
        self.put("elsewhere/core.py", "def load(): pass\n")
        self.put("app/api/routes.py", "from ..db import fetch as get\nfrom ..db import fetch as again\n"
                 "def work():\n    from ..db.core import load as inner\nimport app.db.core as mod\n")
        g = self.resolve()
        for alias in ("get", "again", "inner"):
            self.assertEqual(self.resolved_target("app/api/routes.py", alias), ("app/db/core.py", "load"))
        self.assertEqual(self.resolved_target("app/api/routes.py", "mod"), ("app/db/core.py", "app/db/core.py"))
        links = [e for e in g["edges"] if e["kind"] == "imports" and
                 self.nodes[e["source"]]["name"] == "app/api/routes.py" and self.nodes[e["target"]]["name"] == "load"]
        edge, = links
        self.assertEqual({self.proofs[i]["path"] for i in edge["evidence"]},
                         {"app/api/routes.py", "app/db/__init__.py", "app/db/core.py"})
        self.assertTrue({1, 2} <= {self.proofs[i]["lines"][0] for i in edge["evidence"]
                                    if self.proofs[i]["path"] == "app/api/routes.py"})
        self.assertFalse(g["unresolved"])

    def test_h12_missing_then_cyclic_then_stable(self):
        src = self.put("service/routes.py", "from .helper import help_me\ndef run(): pass\n")
        before = src.read_bytes()
        first = self.resolve()
        self.assertEqual([u["reason"] for u in first["unresolved"]], ["missing_module"])
        self.put("service/helper.py", "from .routes import run\ndef help_me(): pass\n")
        second = self.resolve()
        self.assertFalse(second["unresolved"])
        self.assertEqual(self.resolved_target("service/routes.py", "help_me"), ("service/helper.py", "help_me"))
        cycle, = second["cycles"]
        self.assertEqual({self.nodes[i]["module"] for i in cycle}, {"service/routes.py", "service/helper.py"})
        self.assertEqual(second, self.resolve())
        self.assertEqual(src.read_bytes(), before)

    def test_python_submodule_and_no_suffix_guess(self):
        self.put("p/sub.py", "def only(): pass\n")
        self.put("p/main.py", "from . import sub\nfrom sub import only\nfrom ...outside import x\n"
                 "from .sub import absent\nfrom .sub import *\n")
        g = self.resolve()
        self.assertEqual(self.resolved_target("p/main.py", "sub"), ("p/sub.py", "p/sub.py"))
        self.assertEqual(sum(e["kind"] == "imports" for e in g["edges"]), 1)
        self.assertEqual({u["reason"] for u in g["unresolved"]},
                         {"external_or_missing", "outside_root", "missing_symbol", "wildcard_import"})

    def test_package_init_and_shifted_lines_preserve_links(self):
        self.put("pkg/__init__.py", "from . import service\n")
        self.put("pkg/service.py", "def load(): pass\n")
        self.put("main.py", "from pkg import service\nfrom pkg.service import load\n")
        first = self.resolve()
        self.assertFalse(first["unresolved"])
        self.assertEqual(self.resolved_target("main.py", "service")[0], "pkg/service.py")
        self.put("main.py", "\nfrom pkg import service\nfrom pkg.service import load\n")
        second = self.resolve()
        def triples(g):
            return [(e["source"], e["kind"], e["target"]) for e in g["edges"]]
        self.assertEqual(triples(first), triples(second))
        self.assertNotEqual(first["evidence"], second["evidence"])

    def test_long_reexport_stops_at_budget(self):
        for i in range(70):
            self.put(f"lib/m{i}.py", f"from .m{i+1} import f\n")
        self.put("lib/m70.py", "def f(): pass\n")
        graph = self.resolve()
        self.assertEqual({u["reason"] for u in graph["unresolved"]}, {"resolution_limit"})
        self.assertFalse(graph["cycles"])
        self.assertNotIn("target", self.bindings["lib/m0.py", "f"])
        self.assertEqual(self.resolved_target("lib/m69.py", "f"), ("lib/m70.py", "f"))

    def test_python_dotted_import_binding_depends_on_explicit_alias(self):
        self.put("pkg/__init__.py", "")
        self.put("pkg/sub.py", "")
        self.put("a.py", "import pkg.sub\n")
        self.put("b.py", "import pkg.sub as pkg\n")
        self.put("main.py", "from a import pkg as root\nfrom b import pkg as child\n")
        self.assertFalse(self.resolve()["unresolved"])
        self.assertEqual(self.resolved_target("main.py", "root")[0], "pkg/__init__.py")
        self.assertEqual(self.resolved_target("main.py", "child")[0], "pkg/sub.py")

    @unittest.skipUnless(TS, "structural wheels required")
    def test_local_reexport_cycle_and_markdown(self):
        self.put("core.ts", "export const get = () => 1; import './ui';")
        self.put("lib.ts", "import {get as f} from './core'; export {f as load};")
        self.put("ui.tsx", "import {load} from './lib'; import 'external';")
        g = self.resolve()
        self.assertEqual(self.resolved_target("ui.tsx", "load"), ("core.ts", "get"))
        self.assertEqual(len(g["cycles"][0]), 3)
        self.read("--save-reports")
        md = next(self.output.glob("*/reports/S002/INDEX.md")).read_text(encoding="utf8")
        self.assertIn("Module cycle groups · 1", md)
        self.assertIn("ui.tsx · load → core.ts · get", md)
        self.assertIn("Resolved imports · 3 of 4", md)

    def test_ambiguous_modules_and_symbols_never_create_edges(self):
        self.put("pkg/m.py", "class X: pass\n")
        self.put("pkg/m.pyi", "class X: ...\n")
        self.put("pkg/dup.py", "def f(): pass\ndef f(): pass\n")
        self.put("pkg/a.py", "from .m import X\nfrom .dup import f\nfrom .b import alias\n")
        self.put("pkg/b.py", "from .a import alias\n")
        g = self.resolve()
        self.assertEqual({u["reason"] for u in g["unresolved"]},
                         {"ambiguous_module", "ambiguous_symbol", "reexport_cycle"})
        self.assertFalse([e for e in g["edges"] if e["kind"] != "declares"])

    @unittest.skipUnless(TS, "structural wheels required")
    def test_ts_alias_barrel_local_export_and_star(self):
        self.put("web/tsconfig.json", '{"compilerOptions":{/*local*/ "baseUrl":".", "paths":'
                 '{"@/*":["src/*"],"@/ui/*":["components/*"],},}}')
        self.put("web/components/Button.tsx", "export default function Button(){ return <p/> }\n")
        self.put("web/src/ui/Button.ts", "export default function Button(){}\n")
        self.put("web/model.ts", "interface Ticket {} export { Ticket as Row };\n")
        self.put("web/lib/index.ts", "export {default as Submit} from '@/ui/Button';\nexport * from '../model.js';")
        self.put("web/main.ts", "import {Submit as Go, type Row} from './lib';\nimport * as lib from './lib';\n")
        g = self.resolve()
        self.assertEqual(self.resolved_target("web/main.ts", "Go"), ("web/components/Button.tsx", "Button"))
        self.assertEqual(self.resolved_target("web/main.ts", "Row"), ("web/model.ts", "Ticket"))
        self.assertEqual(self.resolved_target("web/main.ts", "lib")[0], "web/lib/index.ts")
        self.assertFalse(g["unresolved"])
        self.assertEqual(sum(e["kind"] == "reexports" for e in g["edges"]), 2)
        self.assertIn("web/tsconfig.json", {p["path"] for p in self.proofs.values()})
        self.assertEqual(g, self.resolve())

    @unittest.skipUnless(TS, "structural wheels required")
    def test_conflicts_cycles_external_and_unexported(self):
        self.put("a.ts", "export const x=1; const hidden=2; export default x;")
        self.put("b.ts", "export const x=2;")
        self.put("barrel.ts", "export * from './a'; export * from './b';")
        self.put("left.ts", "export {loop} from './right';")
        self.put("right.ts", "export {loop} from './left';")
        self.put("main.ts", "import {x} from './barrel'; import {hidden} from './a'; import d from './barrel';"
                 "import {loop} from './right'; import fs from 'node:fs'; import './skip'; import '../escape';")
        self.put(".gitignore", "skip.ts\n")
        self.put("skip.ts", "export const SECRET=0;")
        g = self.resolve()
        self.assertTrue({"ambiguous_symbol", "missing_symbol", "reexport_cycle", "external_or_missing",
                         "missing_module", "outside_root"} <= {u["reason"] for u in g["unresolved"]})
        self.assertTrue(all("target" not in i for i in g["imports"]))
        self.assertFalse(any(e["kind"] == "imports" for e in g["edges"]))

    @unittest.skipUnless(TS, "structural wheels required")
    def test_alias_config_change_and_unsafe_paths(self):
        self.put("main.ts", "import {get} from '@api';")
        for name in ("a", "b"):
            self.put(name + ".ts", "export function get(){}")
        def config(paths):
            self.put("tsconfig.json", '{"compilerOptions":{"paths":{"@api":' + paths + '}}}')
        config('["./a"]')
        self.resolve()
        self.assertEqual(self.resolved_target("main.ts", "get")[0], "a.ts")
        config('["./b"]')
        self.assertEqual(self.read()["data"]["summary"], "profile_changed")
        self.resolve()
        self.assertEqual(self.resolved_target("main.ts", "get")[0], "b.ts")
        for paths, reason in [('["./a","./b"]', "ambiguous_module"), ('["../a"]', "outside_root"),
                              ('bad', "unsupported_config")]:
            config(paths)
            g = self.resolve()
            self.assertEqual([u["reason"] for u in g["unresolved"]], [reason])
            self.assertNotIn("target", g["imports"][0])


if __name__ == "__main__":
    unittest.main()
