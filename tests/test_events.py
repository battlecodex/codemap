"""Test static messaging boundaries in isolated copies of the skill."""
import json
import unittest

from events_fixture import jobs
from test_operations import state
from test_structural import StructuralFixture, TS


class EventTests(StructuralFixture):
    def capture(self, files):
        for path, text in files.items():
            self.put(path, text)
        return self.read()["data"]

    def view(self, suffix="", code=0, *flags):
        before = state(self.target), state(self.output)
        result = self.invoke("--request", "/read-codebase events" + suffix, *flags, expected=code, no_site=True)
        self.assertEqual(before, (state(self.target), state(self.output)))
        return result["diagnostics"][0]["code"] if code else result["data"]

    @unittest.skipUnless(TS, "combined ticket timeline needs structural grammar")
    def test_ticket_timeline(self):
        from ticket_fixture import ticket_sources
        self.capture(ticket_sources("A"))
        for stage in "BC":
            for file, text in ticket_sources(stage).items():
                self.put(file, text)
            self.invoke("--request", "/update")
        self.assertFalse(self.view(" --at S002")["facts"])
        data = self.view()
        self.assertEqual(data["snapshot"], "S003")
        link, = data["candidates"]
        facts = data["facts"]
        self.assertEqual(facts[link["publisher"]]["topic"], "tickets.listed")
        self.assertEqual(facts[link["consumer"]]["kind"], "consumer")
        self.assertEqual(link["status"], "INFERRED")
        self.assertIsNone(data["delivery"])
        self.assertIsNone(data["consumption"])
        self.assertTrue(set(facts[link["publisher"]]["evidence"]) <= set(link["evidence"]))
        self.assertTrue(set(facts[link["consumer"]]["evidence"]) <= set(link["evidence"]))

    def test_tasks_retries_external_and_proofs(self):
        saved = self.capture(jobs())
        graph, proofs = self.check_graph(saved)
        data = self.view()
        facts = data["facts"]
        nodes = {n["id"]: n for n in data["nodes"]}
        self.assertTrue(all(p == proofs[p["id"]] for p in data["evidence"]))
        for f in facts:
            self.assertIn(f, graph["events"])
            self.assertIn(f["site"], f["evidence"])
            self.assertEqual(proofs[f["site"]]["role"], "events")
            self.assertEqual(proofs[f["site"]]["path"], nodes[f["source"]]["module"])
        link, = data["candidates"]
        pub, worker = facts[link["publisher"]], facts[link["consumer"]]
        self.assertEqual((pub["operation"], pub["queue"]), ("apply_async", "audit"))
        self.assertEqual((worker["topic"], nodes[worker["source"]]["name"]), ("tickets.audit", "record"))
        self.assertEqual(nodes[worker["source"]]["module"], "desk/tasks.py")
        retries = [f for f in facts if f["kind"] == "retry"]
        self.assertEqual({(f["operation"], f["max_retries"]) for f in retries},
                         {("autoretry_for", 4), ("retry", 2)})
        self.assertTrue(all(f["source"] == worker["source"] for f in retries))
        external, = [f for f in facts if f["kind"] == "external"]
        self.assertEqual((external["method"], external["host"]), ("POST", "hooks.invalid"))
        self.assertEqual(external["source"], worker["source"])
        self.assertIn("no_consumer", {u["reason"] for u in data["unresolved"]})
        self.assertFalse(any(e["source"] == pub["source"] and e["target"] == worker["source"]
                             and e["kind"] == "calls" for e in graph["edges"]))
        self.assertNotIn("hidden.invalid", json.dumps(data))

    def test_same_topic_distinct_brokers_duplicate_and_dynamic(self):
        self.capture({"source.py": """from desk.broker import publish as emit
from other.broker import consume as other
from desk.broker import consume
def create(topic):
    emit("tickets.new")
    emit("tickets.duplicate")
    emit(topic)
    emit("tickets.queue", queue="wrong")
@other("tickets.new")
def unrelated(): pass
@consume("tickets.duplicate")
def first(): pass
@consume("tickets.duplicate")
def second(): pass
@consume("tickets.queue", queue="right")
def third(): pass
"""})
        data = self.view()
        self.assertFalse(data["candidates"])
        self.assertTrue({"no_consumer", "ambiguous_consumer", "dynamic_topic", "queue_mismatch"}
                        <= {u["reason"] for u in data["unresolved"]})

    def test_send_task_namespaced_and_delay(self):
        files = jobs()
        files["desk/api.py"] = """from .bus import jobs
from .tasks import record
def emit():
    jobs.send_task("tickets.audit")
    record.delay()
"""
        self.capture(files)
        data = self.view()
        self.assertEqual(len(data["candidates"]), 2)
        workers = [f for f in data["facts"] if f["kind"] == "consumer"]
        self.assertEqual(len(workers), 2)
        self.assertEqual(len({f["namespace"] for f in workers}), 2)
        self.assertEqual(len({f["consumer"] for f in data["candidates"]}), 1)
        self.assertEqual({data["facts"][c["publisher"]]["operation"] for c in data["candidates"]},
                         {"send_task", "delay"})

    def test_incremental_rebinding_and_deletion(self):
        self.capture(jobs())
        old = self.view()
        path = self.put("desk/tasks.py", jobs()["desk/tasks.py"].replace("tickets.audit", "tickets.logged"))
        update = self.invoke("--request", "/update")["data"]
        self.assertEqual(update["run"]["metrics"]["reused"], 3)
        self.assertEqual(update["graph"], self.read()["data"]["graph"])
        self.assertEqual(self.invoke("--request", "/update")["data"]["run"]["actual"], "reuse")
        path.unlink()
        self.invoke("--request", "/update")
        deleted = self.view()
        self.assertFalse(deleted["candidates"])
        self.assertIn("unresolved_task", {u["reason"] for u in deleted["unresolved"]})
        self.assertEqual(self.view(" --at S001")["facts"], old["facts"])
        v2 = self.view(" --at S002")
        self.assertEqual(v2["facts"][v2["candidates"][0]["consumer"]]["topic"], "tickets.logged")

    def test_import_shadowing_and_inert_content(self):
        self.capture({"note.md": "publish('fake')", "fake.py": """import httpx
from broker import publish
from celery import shared_task
def unused(publish, httpx, client):
    publish("fake")
    httpx.get("https://wrong.invalid")
    client.retry()
    client.publish("fake")
    client.get("key")
"""})
        self.assertEqual(self.view()["facts"], [])

    def test_local_app_and_shared_task(self):
        self.capture({"jobs.py": """from celery import Celery, shared_task
from requests import get
app = Celery("jobs")
@app.task(name="audit", queue="events")
def work(): pass
@shared_task
def send(): pass
def submit(url, queue):
    app.send_task("audit")
    app.send_task("audit", queue=queue)
    send.delay(queue="PRIVATE_SENTINEL")
    get(url)
def shadow(app):
    app.send_task("fake")
"""})
        data = self.view()
        self.assertEqual(len(data["candidates"]), 2)
        self.assertEqual({u["reason"] for u in data["unresolved"]}, {"dynamic_queue", "dynamic_or_invalid_url"})
        self.assertNotIn("fake", json.dumps(data))

    def test_relative_broker_and_unpacked_options(self):
        self.capture({"store/api.py": """from .broker import publish
def submit(options):
    publish("job")
    publish("job", **options)
""", "store/worker.py": "from store.broker import consume\n@consume('job')\ndef run(): pass\n",
                      "other/worker.py": "from .broker import consume\n@consume('job')\ndef run(): pass\n"})
        data = self.view()
        link, = data["candidates"]
        self.assertEqual(data["facts"][link["consumer"]]["namespace"], "store.broker")
        self.assertEqual(data["unresolved"][0]["reason"], "dynamic_queue")

    def test_legacy_and_integrity(self):
        from test_graph import GraphTests
        self.capture(jobs())
        GraphTests.replace_object(self, "config_hash", lambda p: p["parser"].pop("events"))
        self.assertEqual(self.view("", 1), "EVENTS_UNAVAILABLE")
        self.assertEqual(self.invoke("--request", "/update")["data"]["run"]["reason"], "PROFILE_CHANGED")
        GraphTests.replace_object(self, "graph_hash", lambda g: g["events"][0].update(site="bad"))
        self.assertEqual(self.view(" --at S001", 1), "INDEX_CORRUPT")

    def test_inventory_empty_and_invalid_flags(self):
        self.invoke("--request", "/read")
        self.assertEqual(self.view("", 1), "GRAPH_UNAVAILABLE")
        self.assertEqual(self.view(" --at S999", 1), "SNAPSHOT_NOT_FOUND")
        self.assertEqual(self.view("", 1, "--save-viewer"), "INVALID_ARGUMENT")
        self.capture({})
        self.assertEqual(self.view()["facts"], [])
