# Read Codebase · events

Result · **ok**

Snapshot · S001 · Lane · local
Active · S003 · Current lane · local

**Delivery and consumption unknown.** No broker, worker or HTTP service was contacted.

## Messaging and service calls

Showing 9 of 9 facts.

| # | Symbol | Kind | Operation | Detail | Status | Saved location |
|---|---|---|---|---|---|---|
| 0 | create | publish | celery.apply\_async | topic tickets.audit · queue audit | INFERRED | desk/api.py L7 |
| 1 | create | publish | celery.send\_task | topic tickets.missing · queue unclaimed · no\_consumer | EXTRACTED | desk/api.py L8 |
| 2 | jobs | app | celery.Celery | — | EXTRACTED | desk/bus.py L2 |
| 3 | record | consumer | celery.task | topic tickets.audit · queue audit | EXTRACTED | desk/tasks.py L3–4 |
| 4 | record | retry | celery.autoretry\_for | max\_retries 4 · backoff | EXTRACTED | desk/tasks.py L4 |
| 5 | record | external | httpx.post | host hooks.invalid | EXTRACTED | desk/tasks.py L7 |
| 6 | record | retry | celery.retry | max\_retries 2 · countdown 8 | EXTRACTED | desk/tasks.py L9 |
| 7 | jobs | app | celery.Celery | — | EXTRACTED | other/tasks.py L2 |
| 8 | unrelated | consumer | celery.task | topic tickets.audit · queue audit | EXTRACTED | other/tasks.py L3 |

## Candidate consumers

Showing 1 of 1 pairs.

- INFERRED · #0 create → #3 record · task\_reference

Use JSON for all facts, evidence and unresolved sites.

- Static evidence from the selected snapshot. Current source and runtime were not checked.
- Static Python broker imports, Celery tasks and direct requests/httpx calls only.
- A matching declaration does not establish routing, delivery, execution, retries or HTTP success.
- Dynamic bindings, custom clients and unrecognized tasks may be absent. HTTP hosts may be internal.
