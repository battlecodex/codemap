# Read Codebase · impact

Result · **ok**

Snapshot · S001 · Lane · local
Active · S002 · Current lane · local
Graph SHA-256 · 741113c0c3d64274b4c41b76cfe80c8989a6f61945d23b4c3d83e9b200665406

**PLANNED** · Assess a possible change to desk/storage.py::change
Target · desk/storage.py L12–20 · 61ccd21d6eee
No change applied. No tests executed by this query.

## Direct callers


| Distance | Consumer → dependency | Relations | Saved source |
|---|---|---|---|
| 1 | desk/api.py::create → desk/storage.py::change | calls | desk/api.py L9 · e0d81d053e17 |

## Transitive callers


| Distance | Consumer → dependency | Relations | Saved source |
|---|---|---|---|
| 2 | tests/test\_api.py::test\_post → desk/api.py::create → desk/storage.py::change | calls → calls | tests/test\_api.py L2 · 06b042ff7332 |

## Other static bindings

No supported links found.

## Imports and re-exports


| Distance | Consumer → dependency | Relations | Saved source |
|---|---|---|---|
| 1 | desk/api.py → desk/storage.py::change | imports | desk/api.py L3 · e0d81d053e17 |
| 1 | tests/test\_import.py → desk/storage.py::change | imports | tests/test\_import.py L1 · 03c1b2816b98 |

## API contracts to review

- POST /tickets · desk/api.py::app · handler · error branches 403 · desk/api.py L7 · e0d81d053e17

## Possible HTTP clients

- POST /tickets · web/client.ts::saveTicket · routing unverified · web/client.ts L2–3 · 5567cf26c6cf
  - UI evidence · app/\(desk\)/tickets/\[id\]/page.tsx::Page, web/TicketForm.tsx::TicketForm, web/TicketForm.tsx::TicketForm.submit, web/client.ts::saveTicket

## Possible asynchronous consumers

- desk/api.py::create → tickets.audit → desk/tasks.py::record · delivery unknown · desk/api.py L10 · e0d81d053e17

## Candidate test files

- tests/test\_api.py · calls · tests/test\_api.py L2 · 06b042ff7332
- tests/test\_import.py · import\_only · tests/test\_import.py L1 · 03c1b2816b98

## Proposed checks · PLANNED

- Review the target declaration and its direct callers before changing it.
- Run tests/test\_api.py
- Inspect import-only candidate tests/test\_import.py
- Check POST /tickets on desk/api.py::app for success and known errors.
- Verify routing, response shape and failure handling in web/client.ts::saveTicket
- Check the message contract independently at desk/api.py::create and desk/tasks.py::record

## Assumptions and gaps

- The selected declaration or module may change. No change is asserted.
- Static callers may depend on its behavior. Imports alone do not establish calls.
- Method and path cannot confirm HTTP routing. A worker declaration cannot confirm delivery.
- Static evidence from the selected snapshot. Current source and runtime were not checked.
- Dynamic dispatch, excluded files and incomplete bindings can hide consumers. A test path does not establish coverage or an executed test.
- delivery\_unverified, http\_routing\_unverified, no\_consumer, unresolved\_links

Static candidates only. See JSON for bounded paths, full evidence and all proposed checks.
