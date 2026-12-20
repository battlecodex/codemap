"""Query backend snapshots without importing the synthetic application."""
from backend_fixture import services
from test_operations import state
from test_structural import StructuralFixture, TS
import unittest


class BackendTests(StructuralFixture):
    def capture(self, files):
        for path, source in files.items():
            self.put(path, source)
        return self.read()["data"]

    def view(self, suffix="", code=0, *flags):
        before = state(self.target), state(self.output)
        r = self.invoke("--request", "/read-codebase backend" + suffix, *flags, expected=code, no_site=True)
        self.assertEqual(before, (state(self.target), state(self.output)))
        return r["diagnostics"][0]["code"] if code else r["data"]

    def test_distinct_services_and_evidence(self):
        saved = self.capture(services())
        data = self.view()
        _, proofs = self.check_graph(saved)
        self.assertTrue(all(p == proofs[p["id"]] for p in data["evidence"]))
        self.assertEqual(len(data["endpoints"]), 2)
        a, b = data["endpoints"]
        self.assertNotEqual(a["id"], b["id"])
        self.assertEqual(a["service"], "desk/main.py::app")
        self.assertEqual(b["service"], "public/main.py::app")
        for item in (a, b):
            self.assertEqual((item["method"], item["path"]), ("GET", "/api/v1/desk/tickets/{id}"))
            self.assertEqual(item["status"], "INFERRED")
            for group in ("via", "middleware", "dependencies", "checks"):
                for index in item[group]:
                    fact = data["facts"][index]
                    self.assertTrue(fact["evidence"] and set(fact["evidence"]) <= proofs.keys())
        def names(item, key):
            return {data["facts"][i]["name"] for i in item[key]}
        self.assertEqual(names(a, "middleware"), {"audit"})
        self.assertEqual(names(b, "middleware"), {"TraceMiddleware"})
        self.assertEqual(names(a, "dependencies"), {"session", "member"})
        self.assertFalse(b["dependencies"] or b["checks"])
        checks = [data["facts"][i] for i in a["checks"]]
        self.assertEqual({c["role"] for c in checks if c["kind"] == "role"}, {"member", "admin"})
        self.assertEqual({c["code"] for c in checks if c["kind"] == "error"}, {403, 404})
        self.assertTrue(any(c.get("exception") == "LookupError" for c in checks))
        self.assertEqual([data["facts"][i]["kind"] for i in a["via"]],
                         ["app", "include", "router", "include", "router", "route"])
        self.assertFalse(data["truncated"])

    def test_reuse_update_history_and_stable_ids(self):
        self.capture(services())
        old = self.view()
        self.put("desk/main.py", "\n" + services()["desk/main.py"])
        self.invoke("--request", "/update")
        self.assertEqual(old["endpoints"][0]["id"], self.view()["endpoints"][0]["id"])
        self.put("desk/group.py", services()["desk/group.py"].replace("/v1", "/v2"))
        update = self.invoke("--request", "/update")["data"]
        self.assertEqual(update["run"]["metrics"]["reused"], 4)
        self.assertEqual(self.view()["endpoints"][0]["path"], "/api/v2/desk/tickets/{id}")
        self.assertEqual(self.read()["data"]["graph"], update["graph"])
        self.assertEqual(self.invoke("--request", "/update")["data"]["run"]["actual"], "reuse")
        (self.target / "desk/group.py").unlink()
        self.invoke("--request", "/update")
        self.assertEqual(len(self.view()["endpoints"]), 1)
        self.assertEqual(self.view(" --at S001")["endpoints"], old["endpoints"])

    def test_dynamic_missing_and_unmounted(self):
        self.capture({"main.py": """from fastapi import FastAPI, APIRouter, Depends
app = FastAPI()
unused = APIRouter()
@unused.get("/unused")
def dead(): pass
@app.get("/x?token=PRIVATE_SENTINEL")
def unsafe(): pass
@app.api_route(PATH, methods=METHODS)
def unknown(user=Depends(factory())): pass
app.include_router(missing, prefix="/v1")
@other.get("/fake")
def fake(): pass
"""})
        data = self.view()
        self.assertFalse(data["endpoints"])
        self.assertTrue({"unknown_path", "unknown_method", "unresolved_router", "unmounted_router"}
                        <= {u["reason"] for u in data["unresolved"]})

    def test_cycles_duplicates_and_methods(self):
        self.capture({"main.py": """from fastapi import APIRouter, FastAPI, Depends
def auth(): pass
app = FastAPI()
r = APIRouter(dependencies=[Depends(auth)])
@r.api_route("/x", methods=["post", "GET"])
def endpoint(): pass
r.include_router(r)
app.include_router(r)
app.add_api_route("/x", endpoint, methods=["POST"])
"""})
        data = self.view()
        self.assertEqual(sorted(e["method"] for e in data["endpoints"]), ["GET", "POST", "POST"])
        self.assertEqual(sum(e["duplicate"] for e in data["endpoints"]), 2)
        self.assertTrue(any(u["reason"] == "router_cycle" for u in data["unresolved"]))

    def test_handler_scope_dependencies_and_missing_prefix(self):
        self.capture({"main.py": """from fastapi import FastAPI, APIRouter, Depends, HTTPException
def token(): pass
def permit(): pass
def audit(): pass
a = FastAPI()
b = FastAPI()
r = APIRouter(dependencies=[Depends(token)])
@a.exception_handler(LookupError)
async def not_found(request, err): pass
@r.post("/save", dependencies=[Depends(audit)])
def save(user):
    if user.role != "editor":
        raise HTTPException(status_code=403)
    def unused():
        raise HTTPException(status_code=409)
a.include_router(r, prefix="/x", dependencies=[Depends(permit)])
b.include_router(r, prefix=PREFIX)
"""})
        data = self.view()
        ep, = data["endpoints"]
        self.assertEqual(ep["path"], "/x/save")
        facts = data["facts"]
        handler, = [facts[i] for i in ep["error_handlers"]]
        self.assertEqual((handler["name"], handler["exception"]), ("not_found", "LookupError"))
        self.assertEqual({facts[i]["name"] for i in ep["dependencies"]}, {"token", "permit", "audit"})
        role, = [facts[i] for i in ep["checks"] if facts[i]["kind"] == "role"]
        error, = [facts[i] for i in ep["checks"] if facts[i]["kind"] == "error"]
        self.assertEqual((error["code"], error["condition"]), (403, role["site"]))
        self.assertIn("unknown_prefix", {u["reason"] for u in data["unresolved"]})

    def test_non_app_and_conditional_registration(self):
        self.capture({"fake.py": """from other import FastAPI
app = FastAPI()
@app.get("/no")
def mock(): pass
""", "main.py": """from fastapi import FastAPI, APIRouter
router = APIRouter()
app = FastAPI()
if enabled:
    app.include_router(router)
@router.get("/unused")
def handler(): pass
"""})
        data = self.view()
        self.assertEqual(data["endpoints"], [])
        self.assertIn("unmounted_router", {u["reason"] for u in data["unresolved"]})

    def test_first_and_last_python_file_do_not_change_profile(self):
        empty = self.capture({})
        file = self.put("main.py", services()["public/main.py"])
        added = self.invoke("--request", "/update")["data"]
        self.assertEqual(added["delta"]["added"], ["main.py"])
        self.assertEqual(len(self.view()["endpoints"]), 1)
        file.unlink()
        removed = self.invoke("--request", "/update")["data"]
        self.assertEqual(removed["delta"]["removed"], ["main.py"])
        self.assertEqual(empty["manifest"]["profile"], removed["manifest"]["profile"])
        self.assertEqual(self.view()["endpoints"], [])
        self.assertEqual(len(self.view(" --at S002")["endpoints"]), 1)

    def test_profiles_flags_and_corruption(self):
        self.invoke("--request", "/read")
        self.assertEqual(self.view("", 1), "GRAPH_UNAVAILABLE")
        self.assertEqual(self.view(" --at S999", 1), "SNAPSHOT_NOT_FOUND")
        self.assertEqual(self.view("", 1, "--save-viewer"), "INVALID_ARGUMENT")
        self.capture(services())
        self.assertEqual(self.view(" --at S001", 1), "GRAPH_UNAVAILABLE")

    def test_legacy_and_dangling(self):
        from test_graph import GraphTests
        self.capture(services())
        GraphTests.replace_object(self, "config_hash", lambda p: p["parser"].pop("backend"))
        self.assertEqual(self.view("", 1), "BACKEND_UNAVAILABLE")
        self.assertEqual(self.invoke("--request", "/update")["data"]["run"]["reason"], "PROFILE_CHANGED")
        GraphTests.replace_object(self, "graph_hash", lambda g: g["backend"][0].update(evidence=["bad"]))
        self.assertEqual(self.view(" --at S001", 1), "INDEX_CORRUPT")

    @unittest.skipUnless(TS, "needs structural parser")
    def test_ticket_policy_move(self):
        from ticket_fixture import ticket_sources
        self.capture(ticket_sources("A"))
        a = self.view()
        for name, content in ticket_sources("B").items():
            self.put(name, content)
        self.invoke("--request", "/update")
        b = self.view()
        for data, path in [(a, "service/routes.py"), (b, "service/policy.py")]:
            ep, = data["endpoints"]
            self.assertEqual(ep["path"], "/tickets")
            checks = [data["facts"][i] for i in ep["checks"]]
            self.assertEqual({f["role"] for f in checks}, {"admin", "member"})
            proofs = {p["id"]: p["path"] for p in data["evidence"]}
            self.assertEqual({proofs[f["site"]] for f in checks}, {path})
        self.assertEqual(a["endpoints"][0]["id"], b["endpoints"][0]["id"])
