"""One synthetic application assembled before scanning. Never execute these files."""
from backend_fixture import services
from database_fixture import tickets as data
from events_fixture import jobs
from frontend_fixture import tickets as ui


def application():
    files = data()
    files.update(ui())
    files.update(jobs())
    files["desk/auth.py"] = services()["desk/auth.py"]
    files["desk/api.py"] = """from fastapi import FastAPI, Depends
from .auth import member
from .storage import change
from .tasks import record as audit
from .bus import jobs
app = FastAPI()
@app.post("/tickets")
def create(db, cache, actor=Depends(member)):
    change(db, cache)
    audit.apply_async(args=["PRIVATE_SENTINEL"], queue="audit")
    jobs.send_task("tickets.missing", queue="unclaimed")
"""
    return files
