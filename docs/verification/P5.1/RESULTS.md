# P5.1 · Penelusuran frontend TS/TSX

19 Desember 2026 · [Roadmap](../../../ROADMAP.md) · [Kontrak](../../contracts.md) · [Contoh hasil S001](example/frontend.md)

## Hasil

Pada [fixture tiket](../../../tests/frontend_fixture.py), permintaan `/read-codebase frontend --at S001` menghasilkan 13 fakta dan 22 referensi bukti. Versi aktif saat itu S002. Query masih menemukan jalur lama setelah wrapper diubah lalu file sumber dihapus. Tidak ada pemindaian ulang atau perubahan pada indeks saat query.

| Langkah yang diperiksa | Bukti pada S001 |
|---|---|
| Kandidat route `/tickets/[id]` dan komponen Page | `app/(desk)/tickets/[id]/page.tsx` L2–4. Grup folder desk tidak menjadi segmen URL. |
| Page merender TicketForm | L3 menggunakan alias Editor. Resolver mengikuti ekspor perantara `web/exports.ts`. |
| Form dan state | `web/TicketForm.tsx` L4 mendeklarasikan title dan setTitle. L9 mengikat onSubmit. L10 membaca title, memanggil setTitle melalui onChange dan memiliki atribut required. |
| Kondisi keluar dan pemanggilan | Handler submit menggunakan title di kondisi return awal L6. L7 memanggil saveTicket melalui alias save. |
| Wrapper HTTP | `web/client.ts` L2–3 memberikan kandidat POST /tickets. Origin dari environment dan aturan rewrite belum diketahui. S002 menyimpan GET /v2. |

Lokasi dan hash bukti berasal dari snapshot yang diminta. `request.via` menunjuk relasi route, renders, event dan calls dalam `facts`. Atribut required dan kondisi keluar adalah bukti statis. Tidak ada klaim bahwa validasi berhasil, halaman aktif, HTTP dikirim atau handler backend tertentu dijalankan.

## Perubahan dan kompatibilitas

- [Parser TS/TSX](../../../skills/read-codebase/scripts/typescript_structure.py) memakai pohon sintaks yang sama dengan deklarasi. [Ekstraksi, resolusi dan tampilan](../../../skills/read-codebase/scripts/frontend.py) memisahkan sintaks yang dapat dipakai ulang dari pengikatan nama saat read atau update. [Structure](../../../skills/read-codebase/scripts/structure.py) menyimpan observasi di graph struktural. Tidak ada dependensi baru.
- [Penyimpanan](../../../skills/read-codebase/scripts/snapshot_store.py) memeriksa sumber, target dan referensi bukti. Profil TS lama tanpa dukungan frontend memberikan FRONTEND_UNAVAILABLE. Update dari profil lama melakukan parse penuh dengan PROFILE_CHANGED. Snapshot lama tidak ditimpa.
- [CLI](../../../skills/read-codebase/scripts/read_codebase.py), [query](../../../skills/read-codebase/scripts/graph_query.py) dan [Markdown](../../../skills/read-codebase/scripts/reports.py) mendukung versi aktif dan ID eksplisit. JSON memuat semua fakta. Markdown menampilkan maksimal 100 fakta dan 10 contoh rantai.
- [Contoh Markdown P4.1](../P4.1/example/S003.md) dan HTML [tunggal](../P4.2/example/graph.html), [pasangan](../P4.3/example/graph.html) serta [cakupan terbatas](../P4.3/example/limited.html) disinkronkan dengan graph baru. Pemeriksaan S003 memastikan simpul, relasi inti, impor, ekspor, siklus dan unresolved tetap sama. Tabel dan diagram P4.1 tetap sama, hash graph berubah.

## Pengujian

Windows, PowerShell, Python 3.12.10, tree-sitter 0.27.0 dan tree-sitter-typescript 0.23.2 di [lingkungan struktural](../P2.1/RESULTS.md). Seluruh sumber uji sintetis. Perintah dari root pengembangan berikut mereproduksi pengujian.

```powershell
.venv\Scripts\python.exe -I -B -m unittest discover -s tests -p test_frontend.py -v
.venv\Scripts\python.exe -I -B -m unittest discover -s tests -p test_resilience.py -k test_h08 -v
.venv\Scripts\python.exe -I -B docs/verification/P5.1/check_frontend.py
.venv\Scripts\python.exe -I -B docs/verification/P5.1/check_limits.py
.venv\Scripts\python.exe -I -B -m unittest discover -s tests
.venv\Scripts\python.exe -I -B docs/verification/P3.3/check_timeline.py
.venv\Scripts\python.exe -I -B docs/verification/P4.1/check_diagrams.py
.venv\Scripts\python.exe -I -B docs/verification/P4.2/check_example.py
.venv\Scripts\python.exe -I -B docs/verification/P4.3/check_example.py
python -B docs/verification/P0.2/check_examples.py
python -B docs/verification/P0.4/check_acceptance.py
```

- [Uji CLI](../../../tests/test_frontend.py) dimulai dengan lima kegagalan saat frontend masih NOT_IMPLEMENTED. Pengujian mencakup resolusi alias, pengikatan state, Route JSX, pages/index, Axios, parameter, nama yang tertutup parameter lokal, import type, wrapper tanpa kaitan UI, mode historis, perubahan profil, referensi bukti yang tidak sah dan pembaruan tanpa perubahan.
- [Replay](check_frontend.py) memakai `-S` saat query untuk memastikan parser tidak dibutuhkan. Update memanfaatkan tiga file dari cache. Marker sintetis dari .env dan query string tidak ditemukan di stdout atau penyimpanan. Gunakan `--save-example` hanya untuk memperbarui contoh setelah meninjau perubahan.
- [Uji tambahan](check_limits.py) dengan 295 fakta mencakup 250 wrapper terpisah, siklus, URL gabungan dan rantai lebih panjang dari 32 langkah. Dua request terhubung ke UI. Jalur panjang menghasilkan `via_truncated=true`. Markdown membatasi tampilan ke 100 fakta.
- Satu regresi awal H08 gagal saat proses induk dan anak menggunakan format cache berbeda selama pengembangan. Simulasi terpisah mereproduksi kegagalan pada observasi guard lama. Format cache TS sekarang menggunakan `syntax-cache-2`. Tes khusus memastikan format sebelumnya memicu CACHE_INVALID dan menghasilkan graph setara setelah ekstraksi ulang. Cache Python murni tetap memakai format awal.
- Regresi akhir atas 16 modul dijalankan dengan `unittest discover` per berkas menggunakan empat proses terpisah dalam 114,42 detik. Dari 174 tes, 173 lulus. Satu tes symlink dilewati karena izin Windows. Sembilan tes frontend juga lulus secara terpisah dalam 41,105 detik dan H08 lulus dalam 2,147 detik.
- Pemetaan dokumen P0.2 dan P0.4 lulus. Sebanyak 26 kasus produk tetap NOT_RUN. Replay P3.3 dan pemeriksa contoh P4.1–P4.3 lulus. Pemeriksaan P4.1 kali ini mencakup Markdown dan data diagram. Render SVG dan interaksi browser P4.4 tidak diulang. Validasi paket skill lulus.

## Batas dan tindak lanjut

Konvensi file dan JSX adalah kandidat. Kasus seperti komponen anonim, pemanggilan dinamis, callback bertingkat, hook khusus, alias klien HTTP dan konfigurasi router kompleks dapat terlewat. Analisis tidak membaca nilai environment atau menjalankan konfigurasi. Nama simbol, pola URL dan path tetap data privat. Hasil `diff` P3 belum membandingkan kontrak UI. Gunakan dua query frontend untuk memeriksa masing-masing snapshot.

Jev melalui OpenRouter tidak tersedia karena kredensial tidak ditemukan. Tidak ada model pengganti. [Handoff](../../../HANDOFF.md) melanjutkan ke P5.2 untuk registrasi router dan bukti backend.
