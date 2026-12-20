"""Synthetic FastAPI declarations. Never import or execute the fixture."""


def services():
    return {
        "desk/main.py": """import fastapi as fa
from .group import group as api
from .auth import session
app = fa.FastAPI(dependencies=[fa.Depends(session)])
@app.middleware("http")
async def audit(request, call_next):
    return await call_next(request)
app.include_router(api, prefix="/api")
""",
        "desk/group.py": """from fastapi import APIRouter as Router
from . import tickets
group = Router(prefix="/v1")
group.include_router(tickets.router, prefix="/desk")
""",
        "desk/auth.py": """from fastapi import Depends, HTTPException
def session(): pass
def member(user=Depends(session)):
    if user.role != "member":
        raise HTTPException(status_code=403, detail="PRIVATE_SENTINEL")
    return user
""",
        "desk/tickets.py": """from fastapi import APIRouter, Depends, HTTPException
from typing import Annotated
from .auth import member
router = APIRouter(prefix="/tickets")
@router.get("/{id}")
async def detail(id: int, actor: Annotated[object, Depends(member)]):
    if actor.role == "admin":
        return id
    try:
        return find_ticket(id)
    except LookupError:
        raise HTTPException(404, "PRIVATE_SENTINEL")
""",
        "public/main.py": """from fastapi import FastAPI
app = FastAPI()
app.add_middleware(TraceMiddleware, key="PRIVATE_SENTINEL")
@app.get("/api/v1/desk/tickets/{id}")
def public_detail(id: int): return id
""",
    }
