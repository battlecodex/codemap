# Read Codebase · flow

Result · **ok**

## Static flows

Snapshot · S003 · Lane · local · Depth · structural
Graph SHA-256 · ce1897f4777e2261d9542a995b8c431b8ea6939475fdcbc81a1abe75ed53df59

Steps follow a static path and source locations. They do not establish execution order, authorization or successful effects. Alternatives and consumers are separate.
Active · S003 · Current lane · local

### GET /tickets · service/app.py::app · list\_tickets

INFERRED · Execution, delivery and consumption unknown.

#### Candidate path

| # | Observation | Status | Saved source |
|---|---|---|---|
| 1 | Board → loadTickets | INFERRED | web/Board.tsx L3 · 2b6115276e85 |
| 2 | GET /tickets · candidate | INFERRED | web/client.ts L2 · 0b4adb1c4509 |
| 3 | GET /tickets → list\_tickets | INFERRED | service/routes.py L8 · 19d8a1391c71 |
| 4 | dependency · require\_user | UNKNOWN | service/routes.py L9 · 19d8a1391c71 |
| 5 | list\_tickets → fetch\_rows | INFERRED | service/routes.py L10 · 19d8a1391c71 |
| 6 | list\_tickets → visible\_rows | INFERRED | service/routes.py L11 · 19d8a1391c71 |
| 7 | list\_tickets → emit\_audit | INFERRED | service/routes.py L12 · 19d8a1391c71 |
| 8 | Publish · tickets.listed | EXTRACTED | service/events.py L2 · 66f18d1b8314 |

#### Decisions and failure paths

| # | Observation | Status | Saved source |
|---|---|---|---|
| 1 | Board · early return | EXTRACTED | web/Board.tsx L4 · 2b6115276e85 |
| 2 | loadTickets · early return | EXTRACTED | web/client.ts L3 · 0b4adb1c4509 |
| 3 | visible\_rows · role == admin · outcome unknown | EXTRACTED | service/policy.py L2 · 923c91ea082d |
| 4 | visible\_rows · role == member · outcome unknown | EXTRACTED | service/policy.py L4 · 923c91ea082d |

#### Possible consumers

| # | Observation | Status | Saved source |
|---|---|---|---|
| 1 | tickets.listed → record\_audit | INFERRED | worker/audit.py L2 · 07c132331743 |

Gaps · delivery\_unverified, http\_routing\_unverified, structural\_only, ui\_route\_unknown, unresolved\_dependency

Use JSON for full hashes and supporting evidence IDs.
