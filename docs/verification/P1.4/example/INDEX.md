# Read Codebase · read

Result · **ok**

- Project · P-90e77ecb48680a6b5f42667a2707e2d4d00942a14af33a58f1c563204ddab371
- Lane · local
- Active snapshot · S002
- Run · R-c8d943f81e30426e8bf7f343a2ad42bd (full, 16 ms)
- Created · S002
- Previous active · S001
- Manifest SHA-256 · 3b83e7c4dffa61e4ad44289ef859e76ea359b44d43db95000e2eb50a77c0a004
- File comparison · changed
- Compared with parent · added (1), modified (1), removed (0)

## Inventory coverage

| Observed | Eligible | Inventoried | Failed | Skipped |
|---:|---:|---:|---:|---:|
| 8 | 5 | 5 | 0 | 3 |

- Skipped · ignore\_config (1), ignored (1), private (1)
- Pruned entries · generated (1)
- Languages · JSON (1), Python (2), TSX (1), Text (1)
- Per-file limit · 1048576 bytes

## Declared stack

- FastAPI — service/requirements.txt
- Next.js — web/package.json
- React — web/package.json
- SQLAlchemy — service/requirements.txt

## Limitations

- Inventory only. No AST, dependency graph or runtime analysis.
- Supported UTF-8 text up to the per-file limit. Ignore rules and safety exclusions apply.
- Frameworks are inferred from supported manifests, not runtime evidence.
- The graph is empty. A snapshot cannot restore source text.
