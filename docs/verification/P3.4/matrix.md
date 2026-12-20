# P3.4 · Update dan read independen

Setiap baris yang lulus memiliki inventaris, profil, graph, bukti, unresolved, siklus, cakupan dan hash yang sama dengan read dari indeks kosong. Jumlah di bawah berasal dari sisi update. Pada profil inventory, hitungan ekstraksi merujuk pada entri inventaris.

| Kasus | Profil | Mode | Alasan full | File | Ekstraksi | Cache | Simpul | Relasi | Bukti | Unresolved | Siklus |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| H01 A | structural | full | NO_BASELINE | 5 | 5 | 0 | 18 | 18 | 33 | 10 | 0 |
| H02 A to B | structural | incremental | — | 6 | 2 | 4 | 21 | 22 | 38 | 10 | 0 |
| H03 B to C via update | structural | incremental | — | 8 | 3 | 5 | 25 | 26 | 47 | 13 | 0 |
| H04 C to C | structural | reuse | — | 8 | 0 | 8 | 25 | 26 | 47 | 13 | 0 |
| H05 A | structural | full | NO_BASELINE | 5 | 5 | 0 | 18 | 18 | 33 | 10 | 0 |
| H05 same size and mtime | structural | incremental | — | 5 | 1 | 4 | 18 | 18 | 33 | 10 | 0 |
| H06 A | structural | full | NO_BASELINE | 5 | 5 | 0 | 18 | 18 | 33 | 10 | 0 |
| H06 rename | structural | incremental | — | 5 | 2 | 3 | 18 | 18 | 33 | 10 | 0 |
| H06 delete | structural | incremental | — | 4 | 0 | 4 | 15 | 14 | 30 | 12 | 0 |
| H06 restore | structural | incremental | — | 5 | 1 | 4 | 18 | 18 | 33 | 10 | 0 |
| H07 TS alias | structural | full | NO_BASELINE | 5 | 4 | 0 | 7 | 6 | 11 | 0 | 0 |
| H07 redirect re-export | structural | incremental | — | 5 | 1 | 3 | 7 | 6 | 11 | 0 | 0 |
| H07 resolver settings | structural | full | GLOBAL_CHANGE | 5 | 4 | 0 | 7 | 6 | 11 | 0 | 0 |
| H10 A | structural | full | NO_BASELINE | 5 | 5 | 0 | 18 | 18 | 33 | 10 | 0 |
| H10 ignore | structural | full | PROFILE_CHANGED | 4 | 4 | 0 | 15 | 14 | 30 | 12 | 0 |
| H10 restore scope | structural | full | PROFILE_CHANGED | 5 | 5 | 0 | 18 | 18 | 33 | 10 | 0 |
| H11 A | structural | full | NO_BASELINE | 5 | 5 | 0 | 18 | 18 | 33 | 10 | 0 |
| H11 add policy | structural | incremental | — | 6 | 2 | 4 | 21 | 22 | 38 | 10 | 0 |
| H11 remove policy | structural | incremental | — | 5 | 1 | 4 | 18 | 18 | 33 | 10 | 0 |
| H12 A | structural | full | NO_BASELINE | 5 | 5 | 0 | 18 | 18 | 33 | 10 | 0 |
| H12 missing helper | structural | incremental | — | 5 | 1 | 4 | 18 | 18 | 34 | 11 | 0 |
| H12 resolve and cycle | structural | incremental | — | 6 | 1 | 5 | 20 | 21 | 37 | 10 | 1 |
| H12 break cycle | structural | incremental | — | 6 | 1 | 5 | 20 | 20 | 36 | 10 | 0 |
| inventory baseline | inventory | full | NO_BASELINE | 2 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| inventory edit | inventory | incremental | — | 2 | 1 | 1 | 0 | 0 | 0 | 0 | 0 |
| inventory unchanged | inventory | reuse | — | 2 | 0 | 2 | 0 | 0 | 0 | 0 | 0 |
| inventory to structural | structural | full | PROFILE_CHANGED | 2 | 1 | 0 | 2 | 1 | 2 | 0 | 0 |
| structural to inventory | inventory | full | PROFILE_CHANGED | 2 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| proof baseline | structural | full | NO_BASELINE | 2 | 2 | 0 | 3 | 3 | 5 | 0 | 0 |
| proof line shift | structural | incremental | — | 2 | 1 | 1 | 3 | 3 | 5 | 0 | 0 |
| proof remove call | structural | incremental | — | 2 | 1 | 1 | 3 | 2 | 4 | 0 | 0 |
