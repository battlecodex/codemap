# Read Codebase · backend

Result · **ok**

Snapshot · S001 · Lane · local
Active · S002 · Current lane · local

## FastAPI candidates

Registrations · 2 · Unknowns · 1

### GET /api/v1/desk/tickets/\{id\} · desk/main.py::app

- Handler · desk/tickets.py::detail · INFERRED
- app · app · desk/main.py L4 · EXTRACTED
- include · api /api · desk/main.py L8 · INFERRED
- router · group /v1 · desk/group.py L3 · EXTRACTED
- include · tickets.router /desk · desk/group.py L4 · INFERRED
- router · router /tickets · desk/tickets.py L4 · EXTRACTED
- route · detail · desk/tickets.py L5 · INFERRED
- middleware · audit · desk/main.py L5 · INFERRED
- dependency · session · desk/main.py L4 · INFERRED
- dependency · member · desk/tickets.py L6 · INFERRED
- dependency · session · desk/auth.py L3 · INFERRED
- error · 403 · then L4 · desk/auth.py L5 · EXTRACTED
- error · 404 · desk/tickets.py L12 · EXTRACTED
- role · \!= member · desk/auth.py L4 · EXTRACTED
- except · LookupError · desk/tickets.py L11–12 · EXTRACTED
- role · == admin · desk/tickets.py L7 · EXTRACTED

### GET /api/v1/desk/tickets/\{id\} · public/main.py::app

- Handler · public/main.py::public\_detail · INFERRED
- app · app · public/main.py L2 · EXTRACTED
- route · public\_detail · public/main.py L4 · INFERRED
- middleware · TraceMiddleware · public/main.py L3 · UNKNOWN

## Unresolved

- unresolved\_middleware · public/main.py L3

Preview up to 50 registrations, 30 facts per group and 50 unknowns. Use JSON for call links, all saved facts and evidence hashes.

- Static evidence from the selected snapshot. Current source and runtime were not checked.
- Static FastAPI candidates only. Actual registration order, runtime execution and authorization were not tested.
- Services are application declarations. Proxies, base URLs, rewrites and frontend matches are unverified.
- Checks include reachable helper functions. A role comparison does not grant access.
- Dynamic factories, conditional registration, class dispatch and other frameworks may be absent.
