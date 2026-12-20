"""Synthetic messaging declarations, never executed."""


def jobs():
    return {
        "desk/bus.py": """from celery import Celery
jobs = Celery("desk", broker="redis://PRIVATE_SENTINEL@hidden.invalid")
""",
        "desk/tasks.py": """from .bus import jobs as app
import httpx
@app.task(name="tickets.audit", queue="audit", bind=True,
          autoretry_for=(TimeoutError,), retry_backoff=True, max_retries=4)
def record(self, ticket):
    try:
        httpx.post("https://hooks.invalid/PRIVATE_SENTINEL?key=PRIVATE_SENTINEL", json=ticket)
    except OSError as err:
        raise self.retry(exc=err, countdown=8, max_retries=2)
""",
        "desk/api.py": """from fastapi import FastAPI
from .tasks import record as audit
from .bus import jobs
app = FastAPI()
@app.post("/tickets")
def create():
    audit.apply_async(args=["PRIVATE_SENTINEL"], queue="audit")
    jobs.send_task("tickets.missing", queue="unclaimed")
""",
        "other/tasks.py": """import celery
jobs = celery.Celery("desk")
@jobs.task(name="tickets.audit", queue="audit")
def unrelated(): pass
""",
    }
