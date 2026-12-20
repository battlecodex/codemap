# Read Codebase · flow

Result · **ok**

## Static flows

Snapshot · S001 · Lane · local · Depth · deep
Graph SHA-256 · 9ec2096400dc000247fbeb5df22c5936de238cc9f985f834e36ce712d6848dd0

Steps follow a static path and source locations. They do not establish execution order, authorization or successful effects. Alternatives and consumers are separate.
Active · S002 · Current lane · local

### POST /tickets · desk/api.py::app · create

INFERRED · Execution, delivery and consumption unknown.

#### Candidate path

| # | Observation | Status | Saved source |
|---|---|---|---|
| 1 | /tickets/\[id\] → Page | INFERRED | app/\(desk\)/tickets/\[id\]/page.tsx L2–4 · f266be72b990 |
| 2 | Page → TicketForm | INFERRED | app/\(desk\)/tickets/\[id\]/page.tsx L3 · f266be72b990 |
| 3 | onSubmit → TicketForm.submit | INFERRED | web/TicketForm.tsx L9 · 6b5f4052d085 |
| 4 | TicketForm.submit → saveTicket | INFERRED | web/TicketForm.tsx L7 · 6b5f4052d085 |
| 5 | POST /tickets · candidate | INFERRED | web/client.ts L2–3 · 5567cf26c6cf |
| 6 | POST /tickets → create | INFERRED | desk/api.py L7 · e0d81d053e17 |
| 7 | dependency · member | INFERRED | desk/api.py L8 · e0d81d053e17 |
| 8 | dependency · session | INFERRED | desk/auth.py L3 · 07f092e14bbd |
| 9 | create → change | INFERRED | desk/api.py L9 · e0d81d053e17 |
| 10 | transaction · begin | INFERRED | desk/storage.py L14 · 61ccd21d6eee |
| 11 | write · update · tickets | INFERRED | desk/storage.py L15 · 61ccd21d6eee |
| 12 | write · add · tickets | INFERRED | desk/storage.py L16 · 61ccd21d6eee |
| 13 | transaction · commit | INFERRED | desk/storage.py L17 · 61ccd21d6eee |
| 14 | cache · delete | INFERRED | desk/storage.py L18 · 61ccd21d6eee |
| 15 | Publish · tickets.audit · queue audit | INFERRED | desk/api.py L10 · e0d81d053e17 |
| 16 | Publish · tickets.missing · queue unclaimed | EXTRACTED | desk/api.py L11 · e0d81d053e17 |

#### Decisions and failure paths

| # | Observation | Status | Saved source |
|---|---|---|---|
| 1 | TicketForm.submit · early return | INFERRED | web/TicketForm.tsx L6 · 6b5f4052d085 |
| 2 | role \!= member · then → HTTP 403 raised | EXTRACTED | desk/auth.py L5 · 07f092e14bbd |
| 3 | change · except Exception | EXTRACTED | desk/storage.py L19–20 · 61ccd21d6eee |
| 4 | except Exception · transaction · rollback | INFERRED | desk/storage.py L20 · 61ccd21d6eee |

#### Possible consumers

| # | Observation | Status | Saved source |
|---|---|---|---|
| 1 | tickets.audit → record | INFERRED | desk/tasks.py L3–4 · be36d5451538 |

Gaps · delivery\_unverified, http\_routing\_unverified, no\_consumer

Use JSON for full hashes and supporting evidence IDs.
