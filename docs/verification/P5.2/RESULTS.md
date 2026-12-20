# P5.2 · Registrasi backend FastAPI

19 Desember 2026 · [Kontrak](../../contracts.md) · [Contoh S001](example/backend.md) · [Handoff](../../../HANDOFF.md)

## Hasil yang dapat diperiksa

Dua aplikasi sintetis mendeklarasikan `GET /api/v1/desk/tickets/{id}`. Query `/read-codebase backend --at S001` mengembalikan dua kandidat dengan ID berbeda, 18 fakta, 39 bukti dan satu referensi yang belum terpecahkan. File sumber penghubung sudah dihapus saat query dilakukan. Versi aktif tetap S002.

| Bukti S001 | `desk/main.py::app` | `public/main.py::app` |
|---|---|---|
| Registrasi | Aplikasi L4 dan include L8. `desk/group.py` L3–4 menyambungkan prefix berikutnya. `desk/tickets.py` L4–5 memberi prefix router dan path operasi. | Aplikasi L2 dengan dekorator rute langsung L4. |
| Prefix dan path | `/api` + `/v1` + `/desk` + `/tickets` + `/{id}` | `/api/v1/desk/tickets/{id}` |
| Handler | `desk/tickets.py::detail` | `public/main.py::public_detail` |
| Middleware | `audit` terhubung ke fungsi lokal | `TraceMiddleware` tercatat di L3. Implementasi tidak tersedia sehingga status UNKNOWN. |
| Dependency | `session` pada aplikasi dan `member` melalui Annotated. `member` juga memakai `session`. | Tidak ada bukti dependency yang didukung. |
| Role dan error | `desk/auth.py` L4–5 memeriksa role berbeda dari member dan memiliki cabang raise 403. `desk/tickets.py` L7 memeriksa admin dan L11–12 menangani LookupError dengan raise 404. | Tidak mewarisi pemeriksaan aplikasi desk. |

Saat update, perubahan `/v1` menjadi `/v2` hanya memengaruhi jalur desk. Empat dari lima file memakai cache. ID rute public tetap sama. Pada [fixture tiket A/B](../../../tests/ticket_fixture.py), bukti pembanding admin dan member berpindah dari routes.py ke policy.py melalui calls. Identitas GET /tickets tetap.

## Implementasi

- [Visitor Python](../../../skills/read-codebase/scripts/python_structure.py) membagikan ID deklarasi ke [pengumpul fakta](../../../skills/read-codebase/scripts/backend_syntax.py). Tidak ada impor modul proyek, eksekusi konfigurasi, instalasi FastAPI atau koneksi layanan.
- [Structure](../../../skills/read-codebase/scripts/structure.py) menyimpan sintaks per file dan mengikat ulang referensi setelah resolusi impor. [Backend](../../../skills/read-codebase/scripts/backend.py) membedakan setiap aplikasi dan memproyeksikan rute, middleware, exception handler, dependency serta pemeriksaan fungsi. [Penyimpanan](../../../skills/read-codebase/scripts/snapshot_store.py) memeriksa referensi dan bukti saat publikasi serta pembacaan graph.
- [CLI](../../../skills/read-codebase/scripts/read_codebase.py) memakai [query snapshot](../../../skills/read-codebase/scripts/graph_query.py) dan [laporan](../../../skills/read-codebase/scripts/reports.py). JSON menyediakan detail lengkap dalam batas penelusuran. Markdown menyediakan pratinjau. Profil Python sebelum P5.2 memberikan BACKEND_UNAVAILABLE dan update dari profil lama memicu PROFILE_CHANGED.
- Acuan sintaks diperiksa melalui Context7 dan dokumentasi FastAPI untuk [registrasi APIRouter](https://fastapi.tiangolo.com/tutorial/bigger-applications/), [middleware](https://fastapi.tiangolo.com/tutorial/middleware/) dan [penanganan error](https://fastapi.tiangolo.com/tutorial/handling-errors/). Hasil pengujian di sini berasal dari analisis statis fixture.

## Reproduksi

Windows PowerShell, Python 3.12.10. Gunakan [lingkungan struktural](../P2.1/RESULTS.md) untuk regresi gabungan Python dan TSX. Replay dua aplikasi memakai `-I -B -S` untuk CLI, termasuk saat capture. Semua data uji berada pada direktori sementara di root pengembangan.

```powershell
.venv\Scripts\python.exe -I -B -m unittest discover -s tests -p test_backend.py -v
.venv\Scripts\python.exe -I -B docs/verification/P5.2/check_backend.py
.venv\Scripts\python.exe -I -B docs/verification/P5.2/check_limits.py
.venv\Scripts\python.exe -I -B -m unittest discover -s tests
.venv\Scripts\python.exe -I -B docs/verification/P3.3/check_timeline.py
.venv\Scripts\python.exe -I -B docs/verification/P4.1/check_diagrams.py
.venv\Scripts\python.exe -I -B docs/verification/P4.2/check_example.py
.venv\Scripts\python.exe -I -B docs/verification/P4.3/check_example.py
.venv\Scripts\python.exe -I -B docs/verification/P5.1/check_frontend.py
.venv\Scripts\python.exe -I -B docs/verification/P5.1/check_limits.py
python -B docs/verification/P0.2/check_examples.py
python -B docs/verification/P0.4/check_acceptance.py
```

- Sebelum implementasi, tujuh skenario awal gagal karena perintah dan metadata backend belum tersedia. Setelah implementasi, sembilan tes awal lulus dalam 33,340 detik. [Modul tes backend](../../../tests/test_backend.py) kini juga mencakup kasus batas profil. Kasus meliputi alias impor, prefix dinamis, siklus, route ganda pada satu layanan, beberapa method, handler exception, dependency bertingkat, registrasi kondisional, kegagalan integritas dan akses historis.
- [Replay](check_backend.py) memeriksa [fixture dua layanan](../../../tests/backend_fixture.py) dan pembandingan Markdown. Penanda sintetis dari .env, detail exception dan opsi middleware tidak muncul pada stdout atau berkas indeks. Query mempertahankan hash dan waktu modifikasi file sumber serta indeks. Gunakan `--save-example` hanya untuk menyegarkan contoh.
- [Uji batas](check_limits.py) memastikan rantai yang terlalu panjang dan 1.024 kemungkinan jalur tidak dilaporkan lengkap. Traversal memberi `truncated=true` dan membatasi hasil lebar menjadi 1.000 identitas berbeda.
- Regresi pertama menemukan kesalahan saat file Python terakhir dihapus. Penanda parser yang semula bergantung pada keberadaan file Python mengubah profil dan menghilangkan delta. Profil struktural kini menyimpan versi parser backend secara tetap. Migrasi dari profil struktural lama memerlukan satu kali parse penuh, termasuk pada proyek tanpa Python. Uji ulang penghapusan pada proyek kembar dan uji penambahan serta penghapusan satu file lulus.
- Regresi akhir menjalankan 17 modul dengan unittest discover per berkas pada empat proses terpisah dalam 127,94 detik. Sebanyak 183 dari 184 tes lulus. Satu tes symlink Windows dilewati karena izin tidak tersedia. Seluruh 10 tes backend lulus dalam 36,922 detik. Validasi paket skill lulus.
- Pemeriksaan P0.2 dan pemetaan dokumen P0.4 lulus. Ke-26 kasus produk tetap NOT_RUN. Timeline P3.3 dan kedua replay P5.1 lulus. Hash graph pada dua contoh P4.1 dan data di tiga contoh HTML P4.2–P4.3 diperbarui. Simpul dan relasi inti contoh S003 tetap sama. Markdown dan HTML cocok dengan ekspor CLI. Render SVG dan interaksi browser tidak diuji ulang karena aset viewer tidak berubah.

## Batas dan langkah lanjut

Cakupan awal terbatas pada pola FastAPI yang terlihat di tingkat modul. Factory dinamis, konfigurasi dari environment, urutan registrasi runtime, handler berbasis kelas, ekspresi hak akses kompleks dan framework lain dapat terlewat. Relasi fungsi adalah kandidat statis. Pemeriksaan role tidak membuktikan otorisasi, dan method serta path tidak membuktikan hubungan ke frontend. Perbandingan kontrak aplikasi otomatis belum tersedia. Perlakukan nama, pola path dan laporan sebagai data privat.

Jev melalui OpenRouter tidak tersedia karena kredensial tidak ditemukan. Tidak ada model pengganti. Tahap berikutnya P5.3 membahas model, migration, relasi, transaksi, akses data dan cache.
