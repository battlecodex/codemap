# Read Codebase · read

Result · **ok**

- Project · P-e2fff99feca37728c6626b3e31956ff469e31e648234cbd19dd7be6a4979c515
- Lane · local
- Active snapshot · S002
- Run · R-2e0927aa8903405db18cb1749c88ac79 (full, 265 ms)
- Created · S002
- Previous active · S001
- Manifest SHA-256 · 60a4df45c9342e482984aa49e0f4067589f2d0caf690597373a0ccf250b207b7
- File comparison · changed
- Compared with parent · added (1), modified (1), removed (0)

## Inventory coverage

| Observed | Eligible | Inventoried | Failed | Skipped |
|---:|---:|---:|---:|---:|
| 9 | 6 | 6 | 0 | 3 |

- Skipped · ignore\_config (1), ignored (1), private (1)
- Pruned entries · generated (1)
- Languages · JSON (1), Python (2), TSX (1), Text (1), TypeScript (1)
- Per-file limit · 1048576 bytes

## Structural analysis

- Parsed files · 4
- Unsupported by parser · JSON (1), Text (1)
- Errors · 0
- Nodes · 8
- Edges · 4
- Imports · 2
- Exports · 5
- Unresolved · 2

### Declarations (first 30)

- service/policy.py L1–1 · function · visible
- service/routes.py L2–2 · function · tickets
- web/Board.tsx L2–2 · function · Board
- web/client.ts L1–1 · function · loadTickets

## Declared stack

- FastAPI — service/requirements.txt
- Next.js — web/package.json
- React — web/package.json
- SQLAlchemy — service/requirements.txt

## Limitations

- Static syntax only. Import targets and runtime behavior remain unverified.
- Supported UTF-8 text up to the per-file limit. Ignore rules and safety exclusions apply.
- Frameworks are inferred from supported manifests, not runtime evidence.
- A snapshot cannot restore source text.
