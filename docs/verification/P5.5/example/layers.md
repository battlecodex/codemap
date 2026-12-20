# Read Codebase · layers

Result · **ok**

Snapshot · S001 · Lane · local
Active · S002 · Current lane · local
Graph SHA-256 · 478ad797a1ab9e6199f57fd3ec15f85b80d98e0f1dcec87be390c1c05b0ee2ca

**Static candidates only.** No application or service was run.

## API contracts

Registrations · 1. Request and response schemas unknown. Duplicate routes are retained.

| ID | Method and path | Service and handler | Dependencies | Check or error | Data sites | Route |
|---|---|---|---|---|---|---|
| A0 | POST /tickets | desk/api.py::app → create | member, session | HTTP 403, role \!= member | write tickets | desk/api.py L7 |

## Frontend → API

| UI path | Request | Candidate | Unverified | Client site |
|---|---|---|---|---|
| /tickets/\[id\] → Page → TicketForm → onSubmit → TicketForm.submit → saveTicket | POST /tickets | A0 INFERRED | env, rewrite | web/client.ts L2–3 |

## Backend and permission branches

- A0 · Reachable from handler · create, change
  - member · role \!= member · then → HTTP 403 · desk/auth.py L4 · desk/auth.py L5

## Database

Declared schema and access candidates. Live schema unknown.

| API | Symbol | Kind | Detail | Status | Site |
|---|---|---|---|---|---|
| — | User | model | users | EXTRACTED | desk/models.py L5 |
| — | User | column | users · id · PK | EXTRACTED | desk/models.py L6 |
| — | Ticket | model | tickets | EXTRACTED | desk/models.py L8 |
| — | Ticket | column | tickets · id · PK | EXTRACTED | desk/models.py L9 |
| — | Ticket | column | tickets · owner\_id | EXTRACTED | desk/models.py L10 |
| — | Ticket | foreign\_key | tickets · owner\_id · users.id · users | INFERRED | desk/models.py L10 |
| — | Ticket | relationship | tickets · users | INFERRED | desk/models.py L11 |
| — | load | cache | get | INFERRED | desk/storage.py L6 |
| — | load | read | select · tickets | INFERRED | desk/storage.py L9 |
| — | load | cache | set | INFERRED | desk/storage.py L10 |
| A0 | change | transaction | begin | INFERRED | desk/storage.py L14 |
| A0 | change | write | update · tickets | INFERRED | desk/storage.py L15 |
| A0 | change | write | add · tickets | INFERRED | desk/storage.py L16 |
| A0 | change | transaction | commit | INFERRED | desk/storage.py L17 |
| A0 | change | cache | delete | INFERRED | desk/storage.py L18 |
| A0 | change | transaction | rollback | INFERRED | desk/storage.py L20 |
| — | upgrade | migration | upgrade · create\_table · tickets | EXTRACTED | versions/001.py L4–5 |
| — | downgrade | migration | downgrade · drop\_table · tickets | EXTRACTED | versions/001.py L7 |

## Events and services

**Delivery and consumption unknown.**

| API | Symbol | Kind | Detail | Candidate or gap | Site |
|---|---|---|---|---|---|
| A0 | create | publish | apply\_async · topic tickets.audit · queue audit | INFERRED → record · desk/tasks.py L3–4 | desk/api.py L10 |
| A0 | create | publish | send\_task · topic tickets.missing · queue unclaimed | no\_consumer | desk/api.py L11 |
| — | jobs | app | Celery | — | desk/bus.py L2 |
| — | record | consumer | task · topic tickets.audit · queue audit | — | desk/tasks.py L3–4 |
| — | record | retry | autoretry\_for · max\_retries 4 | — | desk/tasks.py L4 |
| — | record | external | post · host hooks.invalid | — | desk/tasks.py L7 |
| — | record | retry | retry · max\_retries 2 · countdown 8 | — | desk/tasks.py L9 |
| — | jobs | app | Celery | — | other/tasks.py L2 |
| — | unrelated | consumer | task · topic tickets.audit · queue audit | — | other/tasks.py L3 |

## ERD · declared foreign keys

Arrows point from the referencing field to the referenced field. Cardinality unknown.

```mermaid
flowchart LR
    T1["tickets"]
    T2["users"]
    T1 -->|"FK owner_id to id"| T2
```

## Sequence · one candidate path

Client at web/client.ts L2–3 · A0 · Data at desk/storage.py L15

```mermaid
sequenceDiagram
    participant UI as Interface
    participant C as HTTP client
    participant A as API create
    participant D as Data access
    Note over UI,D: Static candidate only
    UI->>C: onSubmit
    C-->>A: POST /tickets candidate
    Note over A: Role differs from member - true branch raises HTTP 403
    A->>D: change may write tickets
```

## Coverage and limits

- frontend · 13 facts · 0 unmatched requests
- backend · 8 facts · 0 reported gaps
- database · 18 facts · 0 reported gaps
- events · 9 facts · 1 reported gaps
- Static evidence from the selected snapshot. Current source and runtime were not checked.
- Method and path alone cannot verify origin, rewrites or routing. Request and response schemas are unknown.
- Static checks do not prove authorization, call order, database state, delivery or consumption.
- Only recognized patterns are included. Diagram labels are shortened. See saved sites for full names.
- Preview up to 50 rows per table and 10 branches per registration. Use JSON for full details, unresolved sites and saved hashes.
