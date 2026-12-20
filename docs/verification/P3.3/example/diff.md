# Read Codebase · diff

Result · **ok**

- Project · P-tickets
- Lane · local
- Active snapshot · S004

## S001 → S003 · full

- Lanes · local → local

### File changes · 4

- added · service/events.py
- added · service/policy.py
- modified · service/routes.py
- added · worker/audit.py

### Architecture changes

Nodes · added (9), modified (0), removed (2). Edges · added (10), modified (0), removed (2). Evidence only · 12
- added · imports · service/routes.py → service/policy.py::visible\_rows
- added · imports · service/routes.py → service/events.py::emit\_audit
- added · calls · service/routes.py::list\_tickets → service/policy.py::visible\_rows
- added · calls · service/routes.py::list\_tickets → service/events.py::emit\_audit
- added · module · service/events.py L1
- added · function · service/policy.py L1 · visible\_rows
- added · variable · service/policy.py L3 · visible\_rows.visible
- added · variable · service/policy.py L5 · visible\_rows.visible
- added · variable · service/policy.py L7 · visible\_rows.visible
- removed · variable · service/routes.py L12 · list\_tickets.visible
- removed · variable · service/routes.py L14 · list\_tickets.visible
- added · module · worker/audit.py L1
- added · function · worker/audit.py L3 · record\_audit
- added · module · service/policy.py L1
- added · function · service/events.py L2 · emit\_audit
- Declaration links are included in edge totals and detailed in JSON.

### Potential impact

- S003 · service/app.py → service/routes.py

### Limits

- Markdown previews up to 30 entries per list.
- Application contracts and runtime flows are not extracted by this version.
- Impact follows static dependency paths only. Unresolved links can hide consumers.
