# Read Codebase · flow

Result · **ok**

## Static flows

Snapshot · S001 · Lane · local · Depth · deep
Graph SHA-256 · d8b336dbcba77a1c2f4218e46f33d80026d1ea26ed7c2276144fb8a86a9389a2

Steps follow a static path and source locations. They do not establish execution order, authorization or successful effects. Alternatives and consumers are separate.
Active · S002 · Current lane · local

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
| 6 | fetch\_rows · return tickets | EXTRACTED | service/store.py L2 · 76611c64e1df |
| 7 | list\_tickets → visible\_rows | INFERRED | service/routes.py L11 · 19d8a1391c71 |
| 8 | visible\_rows · return visible | EXTRACTED | service/policy.py L8 · 923c91ea082d |
| 9 | list\_tickets → emit\_audit | INFERRED | service/routes.py L12 · 19d8a1391c71 |
| 10 | Publish · tickets.listed | EXTRACTED | service/events.py L2 · 66f18d1b8314 |
| 11 | list\_tickets · Return fields items | EXTRACTED | service/routes.py L13 · 19d8a1391c71 |
| 12 | UI maps response.items · binding unverified | INFERRED | web/Board.tsx L5 · 2b6115276e85 |

#### Decisions and failure paths

| # | Observation | Status | Saved source |
|---|---|---|---|
| 1 | Board · Client status 401 → return | EXTRACTED | web/Board.tsx L4 · 2b6115276e85 |
| 2 | loadTickets · Client status 401 → return | EXTRACTED | web/client.ts L3 · 0b4adb1c4509 |
| 3 | role == admin → assign rows | INFERRED | service/policy.py L3 · 923c91ea082d |
| 4 | not \(role == admin\) and role == member → assign only rows where owner == user.id | INFERRED | service/policy.py L5 · 923c91ea082d |
| 5 | not \(role == admin\) and not \(role == member\) → assign empty list | INFERRED | service/policy.py L7 · 923c91ea082d |

#### Possible consumers

| # | Observation | Status | Saved source |
|---|---|---|---|
| 1 | tickets.listed → record\_audit | INFERRED | worker/audit.py L2 · 07c132331743 |

Gaps · delivery\_unverified, http\_routing\_unverified, response\_binding\_unverified, ui\_route\_unknown, unresolved\_dependency

Use JSON for full hashes and supporting evidence IDs.
