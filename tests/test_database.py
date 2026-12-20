"""Database observations are read from saved objects, never a live service."""
import json
from database_fixture import tickets
from test_structural import StructuralFixture
from test_operations import state


class DatabaseTests(StructuralFixture):
    def capture(self, files):
        for path, content in files.items():
            self.put(path, content)
        return self.read()["data"]

    def view(self, suffix="", code=0, *flags):
        before = state(self.target), state(self.output)
        r = self.invoke("--request", "/read-codebase database" + suffix, *flags, expected=code, no_site=True)
        self.assertEqual(before, (state(self.target), state(self.output)))
        return r["diagnostics"][0]["code"] if code else r["data"]

    def test_models_columns_relations_and_provenance(self):
        saved = self.capture(tickets())
        data = self.view()
        self.assertIsNone(data["live_schema"])
        self.assertEqual(data["snapshot"], "S001")
        graph, proofs = self.check_graph(saved)
        nodes = {n["id"]: n["name"] for n in data["nodes"]}
        self.assertTrue(all(p == proofs[p["id"]] for p in data["evidence"]))
        for f in data["facts"]:
            self.assertIn(f, graph["database"])
            self.assertIn(f["site"], f["evidence"])
            self.assertEqual(proofs[f["site"]]["role"], "database")
            self.assertTrue(set(f["evidence"]) <= proofs.keys())
        mapped = {nodes[f["source"]]: f["table"] for f in data["facts"] if f["kind"] == "model"}
        self.assertEqual(mapped, {"Ticket": "tickets", "User": "users"})
        self.assertEqual(sum(f.get("primary_key") is True for f in data["facts"] if f["kind"] == "column"), 2)
        links = [f for f in data["facts"] if f["kind"] in ("foreign_key", "relationship")]
        self.assertEqual(len(links), 2)
        for f in links:
            self.assertEqual((nodes[f["source"]], nodes[f["target"]]), ("Ticket", "User"))
        self.assertEqual(next(f["reference"] for f in links if f["kind"] == "foreign_key"), "users.id")

    def test_migration_direction_and_orm_cache(self):
        self.capture(tickets())
        data = self.view()
        facts = data["facts"]
        migrations = [f for f in facts if f["kind"] == "migration"]
        self.assertEqual([(f["direction"], f["operation"]) for f in migrations],
                         [("upgrade", "create_table"), ("downgrade", "drop_table")])
        self.assertEqual(migrations[0]["columns"], ["id", "owner_id"])
        self.assertEqual(migrations[0]["references"], ["users.id"])
        self.assertEqual({f["operation"] for f in facts if f["kind"] == "transaction"},
                         {"begin", "commit", "rollback"})
        self.assertEqual({f["operation"] for f in facts if f["kind"] == "cache"}, {"get", "set", "delete"})
        access = [f for f in facts if f["kind"] in ("read", "write")]
        self.assertEqual([(f["kind"], f["operation"]) for f in access],
                         [("read", "select"), ("write", "update"), ("write", "add")])
        self.assertTrue(all(f["table"] == "tickets" and f["target"] for f in access))
        self.assertFalse(data["unresolved"])
        backend = self.invoke("--request", "/read-codebase backend")["data"]
        self.assertIn(access[0]["source"], {c["target"] for c in backend["endpoints"][0]["calls"]})

    def test_alias_refresh_history_and_first_last_model(self):
        self.capture(tickets())
        old = self.view()
        path = self.put("desk/models.py", tickets()["desk/models.py"].replace('"tickets"', '"issues"'))
        updated = self.invoke("--request", "/update")["data"]
        self.assertEqual(updated["run"]["metrics"]["reused"], 3)
        self.assertEqual(next(f["table"] for f in self.view()["facts"] if f["kind"] == "read"), "issues")
        self.assertEqual(updated["graph"], self.read()["data"]["graph"])
        self.assertEqual(self.invoke("--request", "/update")["data"]["run"]["actual"], "reuse")
        path.unlink()
        self.invoke("--request", "/update")
        self.assertTrue(self.view()["unresolved"])
        self.assertFalse(any(f.get("target") for f in self.view()["facts"] if f["kind"] == "read"))
        self.assertEqual(self.view(" --at S001")["facts"], old["facts"])

    def test_dynamic_sql_unbound_objects_and_no_statement_execution(self):
        self.capture({"repo.py": """import sqlalchemy as sa
from sqlalchemy.orm import Session
def demo(session: Session, cache, users):
    stmt = sa.delete(User)
    users.get("key")
    cache.delete("key")
    users.commit()
    session.execute(sa.text("SELECT id FROM users WHERE k='PRIVATE_SENTINEL'"))
    session.execute(sa.text(f"DELETE FROM {dynamic}"))
    session.execute(raw)
"""})
        data = self.view()
        self.assertNotIn("PRIVATE_SENTINEL", json.dumps(data))
        self.assertEqual([f["table"] for f in data["facts"] if f["kind"] == "read"], ["users"])
        self.assertFalse(any(f["kind"] in {"write", "cache", "transaction"} for f in data["facts"]))
        self.assertEqual(len(data["unresolved"]), 2)

    def test_ambiguous_foreign_key_is_not_guessed(self):
        self.capture({"a.py": tickets()["desk/models.py"], "b.py": tickets()["desk/models.py"]})
        links = [f for f in self.view()["facts"] if f["kind"] == "foreign_key"]
        self.assertEqual(len(links), 2)
        self.assertTrue(all(f["status"] == "UNKNOWN" and "target" not in f for f in links))

    def test_async_session_factory_and_query_terminals(self):
        self.capture({"models.py": tickets()["desk/models.py"], "repo.py": """
from sqlalchemy.orm import sessionmaker
from sqlalchemy.ext.asyncio import AsyncSession as AsyncDB
from sqlalchemy import select
from models import Ticket
from functools import lru_cache
make = sessionmaker()
class Repo:
    async def load(self, db: AsyncDB):
        stmt = select(Ticket.id)
        return await db.scalar(stmt)
    def prune(self):
        with make() as db:
            unused = db.query(Ticket)
            db.query(Ticket).filter_by(id=1).delete()
            return db.query(Ticket).first()
@lru_cache(maxsize=16)
def memo(): pass
"""})
        data = self.view()
        names = {n["id"]: n["name"] for n in data["nodes"]}
        ops = [(names[f["source"]], f["kind"], f["operation"], f.get("table")) for f in data["facts"]
               if f["kind"] in ("read", "write", "cache")]
        self.assertEqual(ops, [("Repo.load", "read", "select", "tickets"),
                               ("Repo.prune", "write", "delete", "tickets"),
                               ("Repo.prune", "read", "first", "tickets"),
                               ("memo", "cache", "lru_cache", None)])

    def test_migration_changes_and_schema_qualification(self):
        self.capture({"revision.py": """
from alembic import op as migrate
import sqlalchemy as sa
def upgrade():
    migrate.add_column("tickets", sa.Column("owner", sa.Integer), schema="desk")
    migrate.create_foreign_key("fk", "tickets", "users", ["owner"], ["id"],
                               source_schema="desk", referent_schema="desk")
    migrate.rename_table("users", "owners", schema="desk")
def downgrade():
    migrate.drop_column("tickets", "owner", schema="desk")
"""})
        data = self.view()
        add, fk, rename, drop = data["facts"]
        self.assertEqual(add["table"], "desk.tickets")
        self.assertEqual(fk["references"], ["desk.users.id"])
        self.assertEqual(rename["new_table"], "desk.owners")
        self.assertEqual((drop["direction"], drop["columns"]), ("downgrade", ["owner"]))

    def test_first_last_python_and_shadowed_names(self):
        old = self.capture({})
        path = self.put("a.py", """from sqlalchemy.orm import Session
from redis import Redis
db = Session()
cache = Redis()
def mock(db, cache):
    db.commit()
    cache.get("PRIVATE_SENTINEL")
""")
        self.assertEqual(self.invoke("--request", "/update")["data"]["delta"]["added"], ["a.py"])
        self.assertEqual(self.view()["facts"], [])
        path.unlink()
        new = self.invoke("--request", "/update")["data"]
        self.assertEqual(new["delta"]["removed"], ["a.py"])
        self.assertEqual(old["graph"], new["graph"])

    def test_profile_and_flag_errors(self):
        self.invoke("--request", "/read")
        self.assertEqual(self.view("", 1), "GRAPH_UNAVAILABLE")
        self.assertEqual(self.view(" --at S999", 1), "SNAPSHOT_NOT_FOUND")
        self.assertEqual(self.view("", 1, "--save-viewer"), "INVALID_ARGUMENT")
        self.capture({"empty.py": "pass"})
        self.assertEqual(self.view()["facts"], [])

    def test_legacy_and_corruption(self):
        from test_graph import GraphTests
        self.capture(tickets())
        GraphTests.replace_object(self, "config_hash", lambda p: p["parser"].pop("database"))
        self.assertEqual(self.view("", 1), "DATABASE_UNAVAILABLE")
        self.assertEqual(self.invoke("--request", "/update")["data"]["run"]["reason"], "PROFILE_CHANGED")
        GraphTests.replace_object(self, "graph_hash", lambda g: g["database"][0].update(site="bad"))
        self.assertEqual(self.view(" --at S001", 1), "INDEX_CORRUPT")
