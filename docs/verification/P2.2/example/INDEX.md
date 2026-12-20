# Read Codebase · read

Result · **ok**

- Project · P-c70d569becbef8f28764985a98336adab1d03c180ab1ab1e315b01bf5a8b504c
- Lane · local
- Active snapshot · S002
- Run · R-4753e986534b42e98d5f9aead04010a2 (full, 218 ms)
- Created · S002
- Previous active · S001
- Manifest SHA-256 · 4e59a3f04a906c9f5c6c4384340deea77c6aa4d1fc8e9db32720c5c984501008
- File comparison · changed
- Compared with parent · added (1), modified (0), removed (0)

## Inventory coverage

| Observed | Eligible | Inventoried | Failed | Skipped |
|---:|---:|---:|---:|---:|
| 11 | 8 | 8 | 0 | 3 |

- Skipped · ignore\_config (1), ignored (1), private (1)
- Pruned entries · generated (1)
- Languages · JSON (2), Python (2), TSX (1), Text (1), TypeScript (2)
- Per-file limit · 1048576 bytes

## Structural analysis

- Parsed files · 5
- Unsupported by parser · JSON (2), Text (1)
- Errors · 0
- Nodes · 9
- Edges · 8
- Imports · 3
- Exports · 7
- Unresolved · 0

### Local dependencies

- Resolved imports · 3 of 3
- Resolved re-exports · 1
- Unresolved by reason · none
- Module cycle groups · 1
- Cycle group · service/policy.py, service/routes.py

Inferred local targets (first 30)

- web/Board.tsx · load → web/client.ts · loadTickets
- service/policy.py · tickets → service/routes.py · tickets
- service/routes.py · visible → service/policy.py · visible
- web/api.ts · loadTickets → web/client.ts · loadTickets

### Declarations (first 30)

- service/policy.py L2–2 · function · visible
- service/routes.py L2–2 · function · tickets
- web/Board.tsx L2–2 · function · Board
- web/client.ts L1–1 · function · loadTickets

## Declared stack

- FastAPI — service/requirements.txt
- Next.js — web/package.json
- React — web/package.json
- SQLAlchemy — service/requirements.txt

## Limitations

- Static analysis only. Local targets are inferred. Runtime behavior is unverified.
- Supported UTF-8 text up to the per-file limit. Ignore rules and safety exclusions apply.
- Frameworks are inferred from supported manifests, not runtime evidence.
- A snapshot cannot restore source text.
