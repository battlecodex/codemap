# Read Codebase · impact

Result · **ok**

Snapshot · S001 · Lane · local
Active · S002 · Current lane · local
Graph SHA-256 · a96743497820080a26d9fd67e7277b80ec026f8e8ea9d1b6a2dcb8a198ed1d77

**PLANNED** · Assess a possible change to service/events.py::emit\_audit
Target · service/events.py L2 · 66f18d1b8314
No change applied. No tests executed by this query.

## Direct callers


| Distance | Consumer → dependency | Relations | Saved source |
|---|---|---|---|
| 1 | service/routes.py::list\_tickets → service/events.py::emit\_audit | calls | service/routes.py L12 · 19d8a1391c71 |

## Transitive callers


| Distance | Consumer → dependency | Relations | Saved source |
|---|---|---|---|
| 2 | tests/test\_api.py::test\_list → service/routes.py::list\_tickets → service/events.py::emit\_audit | calls → calls | tests/test\_api.py L2 · d10af765a29f |

## Other static bindings

No supported links found.

## Imports and re-exports


| Distance | Consumer → dependency | Relations | Saved source |
|---|---|---|---|
| 1 | service/routes.py → service/events.py::emit\_audit | imports | service/routes.py L1 · 19d8a1391c71 |
| 1 | tests/test\_import.py → service/events.py::emit\_audit | imports | tests/test\_import.py L1 · e9941b93851f |

## API contracts to review

- GET /tickets · service/app.py::app · handler · service/routes.py L8 · 19d8a1391c71

## Possible HTTP clients

- GET /tickets · web/client.ts::loadTickets · routing unverified · web/client.ts L2 · 0b4adb1c4509
  - UI evidence · web/Board.tsx::Board

## Possible asynchronous consumers

- service/events.py::emit\_audit → tickets.listed → worker/audit.py::record\_audit · delivery unknown · service/events.py L2 · 66f18d1b8314

## Candidate test files

- tests/test\_api.py · calls · tests/test\_api.py L2 · d10af765a29f
- tests/test\_import.py · import\_only · tests/test\_import.py L1 · e9941b93851f

## Proposed checks · PLANNED

- Review the target declaration and its direct callers before changing it.
- Run tests/test\_api.py
- Inspect import-only candidate tests/test\_import.py
- Check GET /tickets on service/app.py::app for success and known errors.
- Verify routing, response shape and failure handling in web/client.ts::loadTickets
- Check the message contract independently at service/events.py::emit\_audit and worker/audit.py::record\_audit

## Assumptions and gaps

- The selected declaration or module may change. No change is asserted.
- Static callers may depend on its behavior. Imports alone do not establish calls.
- Method and path cannot confirm HTTP routing. A worker declaration cannot confirm delivery.
- Static evidence from the selected snapshot. Current source and runtime were not checked.
- Dynamic dispatch, excluded files and incomplete bindings can hide consumers. A test path does not establish coverage or an executed test.
- delivery\_unverified, http\_routing\_unverified, unresolved\_links

Static candidates only. See JSON for bounded paths, full evidence and all proposed checks.
