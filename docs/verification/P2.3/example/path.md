# Read Codebase · graph

Result · **ok**

- Project · P-b271a32ca8c0e2cc60f31d091b3aed47f25c6b5616f14faca1a2c6d6e13d6c85
- Lane · local
- Active snapshot · S002

- Snapshot · S001
- View · path
- Graph SHA-256 · 2563ad19094e2d2b84e43eb3233d8f9cf677c2c870931c2535e6c2334b35ecf8
- Snapshot totals · edges (11), nodes (10), unresolved (0)
- Maximum depth · 3
- Path · dashboard → list\_tickets → fetch\_rows

## Nodes

- service/routes.py · list\_tickets · N-7bc30b9cb8147c4b214e542704158182464546f2e4376665b6717e0119a1d546-1
- service/routes.py · dashboard · N-907baa381d1f2f66dcaeddaf6e8047bcf2b1ec752aeba85d2f864921a1d84ca0-1
- service/store.py · fetch\_rows · N-c649230785a9f30630b3a0ddbae82d458c1f0d32f9c5ca84ee9534f1009348bb-1

## Edges

- dashboard → list\_tickets · calls · INFERRED
- list\_tickets → fetch\_rows · calls · INFERRED

## Evidence

- service/routes.py L1–1 · fetch
- service/routes.py L3–4 · list\_tickets
- service/routes.py L4–4 · call · fetch
- service/routes.py L6–7 · dashboard
- service/routes.py L7–7 · call · list\_tickets
- service/store.py L1–1 · fetch\_rows

## Limitations

- Static evidence from the selected snapshot. Current source and runtime were not checked.
