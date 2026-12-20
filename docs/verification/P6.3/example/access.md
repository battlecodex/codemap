# Read Codebase · ask

Result · **ok**

Snapshot · S001 · Lane · local
Active · S002 · Current lane · local
Graph SHA-256 · d8b336dbcba77a1c2f4218e46f33d80026d1ea26ed7c2276144fb8a86a9389a2
Files inventoried · 9

## Static evidence · INFERRED

Context · 8402 / 16384 bytes · Matches · 1
- steps · GET /tickets → list\_tickets · INFERRED · service/routes.py L8 · 19d8a1391c71
- alternatives · role == admin → assign rows · INFERRED · service/policy.py L3 · 923c91ea082d
- alternatives · not \(role == admin\) and role == member → assign only rows where owner == user.id · INFERRED · service/policy.py L5 · 923c91ea082d
- alternatives · not \(role == admin\) and not \(role == member\) → assign empty list · INFERRED · service/policy.py L7 · 923c91ea082d
- steps · dependency · require\_user · UNKNOWN · service/routes.py L9 · 19d8a1391c71
- list\_tickets → visible\_rows · calls · INFERRED · service/routes.py L11 · 19d8a1391c71

### Selected declarations

- list\_tickets · service/routes.py L9–13 · 19d8a1391c71
- service/routes.py · service/routes.py L1–13 · 19d8a1391c71
- visible\_rows · service/policy.py L1–8 · 923c91ea082d

## Limits

Gaps · delivery\_unverified, http\_routing\_unverified, response\_binding\_unverified, runtime\_unverified, ui\_route\_unknown, unresolved\_dependency
Static evidence from the selected snapshot. Current source and runtime were not checked.
