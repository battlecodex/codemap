"""Synthetic ticket project shared by timeline and equivalence checks. Never execute it."""
POLICY = """    if user.role == "admin":
        visible = rows
    elif user.role == "member":
        visible = [row for row in rows if row["owner"] == user.id]
    else:
        visible = []
"""
HANDLER = """from .store import fetch_rows
from fastapi import APIRouter, Depends
from auth import require_user

router = APIRouter(prefix="/tickets")
@router.get("")
def list_tickets(user=Depends(require_user)):
    rows = fetch_rows()
"""


def ticket_sources(stage):
    if stage not in ("A", "B", "C"):
        raise ValueError(stage)
    sources = {}
    put = sources.__setitem__
    put("web/client.ts", """export async function loadTickets(){
    const response = await fetch("https://tickets.invalid/tickets", {method:"GET"})
    if(response.status === 401) return {status:401}
    return response.json()
}
""")
    put("web/Board.tsx", """import { loadTickets } from "./client"
export async function Board(){
    const response = await loadTickets()
    if(response.status === 401) return <p>Sign in</p>
    return <ul>{response.items.map(item => <li>{item.id}</li>)}</ul>
}
""")
    put("service/app.py", "from fastapi import FastAPI\nfrom .routes import router\n"
                          "app = FastAPI(title='tickets')\napp.include_router(router)\n")
    put("service/store.py", 'tickets = [{"id":"T1","owner":"U1"},{"id":"T2","owner":"U2"}]\n'
                            'def fetch_rows(): return tickets\n')
    end = '    return {"items": visible}\n'
    put("service/routes.py", HANDLER + POLICY + end)
    if stage == "A":
        return sources
    put("service/policy.py", "def visible_rows(user, rows):\n" + POLICY + "    return visible\n")
    handler = "from .policy import visible_rows\n" + HANDLER + "    visible = visible_rows(user, rows)\n"
    put("service/routes.py", handler + end)
    if stage == "B":
        return sources
    put("service/events.py", "from broker import publish\ndef emit_audit(): publish('tickets.listed')\n")
    put("worker/audit.py", "from broker import consume\n@consume('tickets.listed')\ndef record_audit(event): pass\n")
    put("service/routes.py", "from .events import emit_audit\n" + handler + "    emit_audit()\n" + end)
    return sources
