"""P0.3 candidate probes. Only generated inputs in a private temporary directory."""
import ast
from contextlib import closing
from hashlib import sha256
from importlib.metadata import version
import json
from pathlib import Path
import platform
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter

if not __debug__:
    raise SystemExit("Run without -O")
root = Path(__file__).resolve().parents[3]
work = root / ".p03-probe"
sys.path.insert(0, str(work / "lib"))
import tree_sitter_python as py
import tree_sitter_typescript as js
from tree_sitter import Language, Parser

sources = {
    "api.py": "from store import rows\ndef tickets():\n    return rows()\n",
    "client.ts": "export const identity = <T>(value: T): T => value\n",
    "Board.tsx": 'import {identity} from "./client"\nexport const Board = () => <p>{identity("é")}</p>\n',
}
invalid = {"api.py": "def (:", "client.ts": "export const x: = ", "Board.tsx": "const x = <div>"}
grammars = {"api.py": py.language, "client.ts": js.language_typescript, "Board.tsx": js.language_tsx}
expected = {"api.py": {"import_from_statement", "function_definition", "call"},
            "client.ts": {"type_parameters", "arrow_function"},
            "Board.tsx": {"import_statement", "jsx_element", "call_expression"}}


def parsers(folder):
    tree = ast.parse((folder / "api.py").read_bytes())
    assert isinstance(tree.body[0], ast.ImportFrom)
    assert isinstance(tree.body[1].body[0].value, ast.Call)
    try:
        ast.parse(invalid["api.py"])
    except SyntaxError:
        pass
    else:
        raise AssertionError("ast accepted malformed Python")
    print("PASS ast: import, call and syntax error")
    for name, fn in grammars.items():
        parser = Parser(Language(fn()))
        data = (folder / name).read_bytes()
        node = parser.parse(data).root_node
        assert not node.has_error and parser.parse(invalid[name].encode()).root_node.has_error
        stack, kinds = [node], set()
        while stack:
            item = stack.pop()
            kinds.add(item.type)
            if item.type == "call_expression":
                assert data[item.start_byte:item.end_byte].decode() == 'identity("é")'
                assert item.start_point.row == 1
            stack.extend(item.named_children)
        assert expected[name] <= kinds, (name, kinds)
    # Record the grammar discrepancy with the compiler in probe.cjs.
    tsx = Parser(Language(js.language_tsx()))
    assert not tsx.parse(sources["client.ts"].encode()).root_node.has_error
    assert tsx.parse(b"const id = <number>x").root_node.has_error
    assert Parser(Language(js.language_typescript())).parse(sources["Board.tsx"].encode()).root_node.has_error
    print("OBS Tree-sitter TSX accepts generic arrow <T>")
    print("PASS Tree-sitter: PY/TS/TSX valid, invalid, byte span, TS vs TSX")
    tool = Path(__file__).with_name("probe.cjs")
    ts = work / "ts/node_modules/typescript"
    assert ts.is_dir()
    subprocess.run(["node", str(tool), str(ts), str(folder), json.dumps(invalid)],
                   cwd=work, check=True, timeout=30)


def storage(out):
    payload = b'{"nodes":["api.tickets"]}'
    key = sha256(payload).hexdigest()
    # JSON control: two self-contained documents repeat the same payload.
    for s in ("S001", "S002"):
        doc = {"id": s, "graph": json.loads(payload)}
        path = out / (s + ".json")
        path.write_text(json.dumps(doc), encoding="utf8")
        assert json.loads(path.read_text(encoding="utf8")) == doc
    print("PASS JSON: two standalone documents, two graph copies")
    db = out / "history.sqlite"
    with closing(sqlite3.connect(db, timeout=0)) as c:
        c.executescript("""
            CREATE TABLE objects(hash TEXT PRIMARY KEY, body BLOB NOT NULL);
            CREATE TABLE versions(id TEXT PRIMARY KEY, parent TEXT, hash TEXT);
            CREATE TABLE active(id TEXT PRIMARY KEY);
        """)
        for s, parent in [("S001", None), ("S002", "S001")]:
            with c:
                c.execute("INSERT OR IGNORE INTO objects VALUES (?,?)", (key, payload))
                c.execute("INSERT INTO versions VALUES (?,?,?)", (s, parent, key))
                c.execute("DELETE FROM active")
                c.execute("INSERT INTO active VALUES (?)", (s,))
        try:
            with c:
                c.execute("INSERT INTO versions VALUES ('S003','S002',?)", (key,))
                c.execute("UPDATE active SET id='S003'")
                with closing(sqlite3.connect(db, timeout=0)) as other:
                    assert other.execute("SELECT id FROM active").fetchone() == ("S002",)
                    try:
                        other.execute("BEGIN IMMEDIATE")
                    except sqlite3.OperationalError as err:
                        assert err.sqlite_errorcode == sqlite3.SQLITE_BUSY
                    else:
                        raise AssertionError("second writer succeeded")
                raise InterruptedError("injected rollback")
        except InterruptedError:
            pass
    with closing(sqlite3.connect(db)) as c:
        assert c.execute("SELECT * FROM objects").fetchall() == [(key, payload)]
        assert c.execute("SELECT id,parent FROM versions ORDER BY id").fetchall() == [
            ("S001", None), ("S002", "S001")]
        assert c.execute("SELECT id FROM active").fetchone() == ("S002",)
    print("PASS SQLite: 2 versions, 1 object, isolated reader, busy writer, rollback, reopen")


start = perf_counter()
print(platform.system(), platform.machine(), platform.python_version(), "SQLite", sqlite3.sqlite_version)
for package in ("tree-sitter", "tree-sitter-python", "tree-sitter-typescript"):
    print(package, version(package))
with TemporaryDirectory(dir=work, prefix="probe space ") as scratch:
    base = Path(scratch)
    target = base / "contoh ü"
    target.mkdir()
    for filename, content in sources.items():
        (target / filename).write_bytes(content.encode())
    parsers(target)
    storage(base)
    assert {p.name: p.read_bytes() for p in target.iterdir()} == {
        name: src.encode() for name, src in sources.items()}
print(f"PASS unchanged inputs, no Git, space and Unicode ({perf_counter()-start:.3f}s)")
