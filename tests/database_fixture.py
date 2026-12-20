"""Synthetic Python data layer. Only scanned, never imported."""


def tickets():
    return {
        "desk/models.py": """import sqlalchemy as sa
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
class Base(DeclarativeBase): pass
class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
class Ticket(Base):
    __tablename__ = "tickets"
    id = sa.Column(sa.Integer, primary_key=True)
    owner_id = sa.Column(sa.Integer, sa.ForeignKey("users.id"))
    owner: Mapped[User] = relationship("User")
""",
        "desk/storage.py": """from sqlalchemy import select as find, update
from sqlalchemy.orm import Session
from redis import Redis
from .models import Ticket as Issue
def load(db: Session, cache: Redis):
    hit = cache.get("PRIVATE_SENTINEL")
    if hit:
        return hit
    rows = db.scalars(find(Issue).where(Issue.id > 0))
    cache.set("PRIVATE_SENTINEL", rows)
    return rows
def change(db: Session, cache: Redis):
    try:
        with db.begin():
            db.execute(update(Issue).values(owner_id=1))
            db.add(Issue())
        db.commit()
        cache.delete("PRIVATE_SENTINEL")
    except Exception:
        db.rollback()
""",
        "versions/001.py": """from alembic import op
import sqlalchemy as sa
def upgrade():
    op.create_table("tickets", sa.Column("id", sa.Integer, primary_key=True),
                    sa.Column("owner_id", sa.Integer, sa.ForeignKey("users.id")))
def downgrade():
    op.drop_table("tickets")
""",
        "desk/api.py": """from fastapi import FastAPI
from .storage import load
app = FastAPI()
@app.get("/tickets")
def board(db, cache):
    return load(db, cache)
""",
    }
