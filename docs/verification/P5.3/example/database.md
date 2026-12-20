# Read Codebase · database

Result · **ok**

Snapshot · S001 · Lane · local
Active · S002 · Current lane · local

**Live database state unknown.** No database or cache was queried.

## Declared models and relations

Showing 7 of 7 facts.

| Symbol | Kind | Table | Detail | Status | Saved location |
|---|---|---|---|---|---|
| User | model | users | — | EXTRACTED | desk/models.py L5 |
| User | column | users | id · primary key | EXTRACTED | desk/models.py L6 |
| Ticket | model | tickets | — | EXTRACTED | desk/models.py L8 |
| Ticket | column | tickets | id · primary key | EXTRACTED | desk/models.py L9 |
| Ticket | column | tickets | owner\_id | EXTRACTED | desk/models.py L10 |
| Ticket | foreign\_key | tickets | owner\_id · users.id · → User | INFERRED | desk/models.py L10 |
| Ticket | relationship | tickets | owner · → User | INFERRED | desk/models.py L11 |

## Migration source

Showing 2 of 2 facts.

| Symbol | Kind | Table | Detail | Status | Saved location |
|---|---|---|---|---|---|
| upgrade | migration | tickets | upgrade · create\_table · columns id, owner\_id · references users.id | EXTRACTED | versions/001.py L4–5 |
| downgrade | migration | tickets | downgrade · drop\_table | EXTRACTED | versions/001.py L7 |

## Access, transactions and cache

Showing 9 of 9 facts.

| Symbol | Kind | Table | Detail | Status | Saved location |
|---|---|---|---|---|---|
| load | cache | — | redis · get | INFERRED | desk/storage.py L6 |
| load | read | tickets | select · → Ticket | INFERRED | desk/storage.py L9 |
| load | cache | — | redis · set | INFERRED | desk/storage.py L10 |
| change | transaction | — | begin | INFERRED | desk/storage.py L14 |
| change | write | tickets | update · → Ticket | INFERRED | desk/storage.py L15 |
| change | write | tickets | add · → Ticket | INFERRED | desk/storage.py L16 |
| change | transaction | — | commit | INFERRED | desk/storage.py L17 |
| change | cache | — | redis · delete | INFERRED | desk/storage.py L18 |
| change | transaction | — | rollback | INFERRED | desk/storage.py L20 |

Use JSON for the complete evidence, locations and hashes.

- Static evidence from the selected snapshot. Current source and runtime were not checked.
- Declarations and migration operations do not establish the live schema or applied revisions.
- Session and cache operations are static candidates. Execution, commit success and cached contents are unknown.
- Coverage is limited to supported Python SQLAlchemy, Alembic, Redis and functools patterns.
- Dynamic statements, other drivers, custom wrappers and implicit writes may be missing.
