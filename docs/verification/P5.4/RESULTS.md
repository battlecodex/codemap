# P5.4 · Event, worker dan layanan eksternal

19 Desember 2026 · [Kontrak](../../contracts.md) · [Contoh S001](example/events.md) · [Handoff](../../../HANDOFF.md)

## Hasil penelusuran

Pada [fixture antrean audit](../../../tests/events_fixture.py), S001 menghasilkan 9 fakta dan 17 bukti. Handler FastAPI `POST /tickets` memuat dua lokasi publish. Hanya satu memiliki kandidat worker. Pengiriman dan konsumsi tetap tidak diketahui. Tidak ada aplikasi, broker, worker, database aplikasi atau layanan HTTP yang dijalankan.

| Bukti S001 | Temuan |
|---|---|
| `desk/api.py` L5–7 | ID handler dari backend sama dengan `source` pada `apply_async` ke queue audit. Alias impor mengarah ke task `record`. |
| `desk/tasks.py` L3–4 dan `other/tasks.py` L3 | Dua deklarasi `tickets.audit` dengan queue sama dimiliki dua aplikasi berbeda. Hanya `record` yang terhubung ke handler. |
| `desk/api.py` L8 | `send_task` untuk `tickets.missing` menyebut queue unclaimed. Tidak ada consumer yang cocok dalam snapshot. |
| `desk/tasks.py` L4 dan L9 | Dekorator menyebut autoretry, backoff dan batas 4. Cabang exception memanggil retry dengan batas 2 dan countdown 8. Keduanya dicatat terpisah. |
| `desk/tasks.py` L7 | Ada lokasi HTTP POST ke `hooks.invalid`. Path, query dan body tidak masuk fakta event. |

[Replay CLI](check_events.py) memperbarui hanya file worker di S002. Tiga file memakai ulang cache sintaks. Publisher yang sama sekarang menunjuk `tickets.logged`. Penghapusan file worker pada S003 menghasilkan `unresolved_task` tanpa pasangan yang keliru ke aplikasi lain. Query S001 dan S002 setelah penghapusan tetap berhasil. Hash dan waktu modifikasi file input serta indeks sama sebelum dan sesudah kueri. Penanda sintetis di URL broker, argumen task, URL HTTP, .env dan SQLite tiruan tidak ditemukan di output CLI atau indeks.

Pada [fixture tiket lintas lapisan](../../../tests/ticket_fixture.py), S002 belum memiliki fakta event. S003 menambahkan publish dan deklarasi consumer `tickets.listed`. Kandidat berstatus INFERRED dan menyertakan bukti dari kedua sisi. Tidak dibuat edge calls ke worker.

## Implementasi dan batas

[Ekstraktor AST](../../../skills/read-codebase/scripts/events_syntax.py) mengumpulkan sintaks per file Python. [Resolver](../../../skills/read-codebase/scripts/resolver.py) menangani nama lokal dan impor untuk data serta event. [Proyeksi events](../../../skills/read-codebase/scripts/events.py) mengelompokkan consumer dengan indeks deklarasi task atau kombinasi provider, namespace dan topik. Nama queue yang bertentangan, nilai dinamis dan kandidat ganda mencegah tautan otomatis.

Cakupan awal meliputi konvensi modul broker, Celery, panggilan langsung requests dan httpx. Rujukan sintaks Celery diperiksa lewat Context7 dan dokumentasi [Calling Tasks](https://docs.celeryq.dev/en/stable/userguide/calling.html) serta [Tasks](https://docs.celeryq.dev/en/stable/userguide/tasks.html). Argumen `delay` dianggap payload. `apply_async` dapat menyebut opsi queue. Dukungan terbatas pada pola yang bisa diikat secara statis. Wrapper khusus, registrasi dinamis, nama task otomatis pada pengiriman berdasarkan string, routing broker, setelan retry dari konfigurasi dan klien HTTP berbasis instance dapat terlewat. Periksa label, hostname dan path sebelum membagikan hasil.

## Reproduksi

Windows, Python 3.12.10. Jalankan di root pengembangan dengan lingkungan P2.1 untuk fixture TS/TSX. Replay Python memakai `-S` untuk proses CLI. Opsi `--save-example` pada check_events.py khusus penyegaran contoh. Semua file proyek uji dibuat di direktori sementara dalam root skill.

```powershell
.venv\Scripts\python.exe -I -B -m unittest discover -s tests -p test_events.py -v
.venv\Scripts\python.exe -I -B docs/verification/P5.4/check_events.py
.venv\Scripts\python.exe -I -B -S docs/verification/P5.4/check_limits.py
.venv\Scripts\python.exe -I -B docs/verification/P5.3/check_database.py
.venv\Scripts\python.exe -I -B -m unittest discover -s tests
.venv\Scripts\python.exe -I -B docs/verification/P5.2/check_backend.py
.venv\Scripts\python.exe -I -B docs/verification/P5.2/check_limits.py
.venv\Scripts\python.exe -I -B docs/verification/P5.1/check_frontend.py
.venv\Scripts\python.exe -I -B docs/verification/P5.1/check_limits.py
.venv\Scripts\python.exe -I -B docs/verification/P3.3/check_timeline.py
.venv\Scripts\python.exe -I -B docs/verification/P4.1/check_diagrams.py
.venv\Scripts\python.exe -I -B docs/verification/P4.2/check_example.py
.venv\Scripts\python.exe -I -B docs/verification/P4.3/check_example.py
python -B docs/verification/P0.2/check_examples.py
python -B docs/verification/P0.4/check_acceptance.py
```

- Delapan skenario awal gagal sebelum implementasi. Pemeriksaan contoh pertama kemudian menemukan worker dari aplikasi lokal terlewat karena assignment menutupi deklarasi. Koreksi membatasi pengecualian pada deklarasi aplikasi yang dikenali dan tunggal. [Sepuluh tes P5.4](../../../tests/test_events.py) lulus dalam 47,818 detik termasuk shadowing, alias, import relatif, queue dinamis, snapshot lama dan integritas bukti.
- [Uji batas](check_limits.py) memakai 5.000 publisher dan 5.000 consumer di memori. Satu topik bersama menghasilkan 5.000 kasus ambigu dan nol tautan dalam 0,031 detik. Topik unik menghasilkan 5.000 pasangan dalam 0,062 detik. Markdown membatasi pratinjau ke 50 fakta dan 50 pasangan. Pengukuran ini tidak mencakup pemindaian, penyimpanan SQLite atau serialisasi respons lengkap.
- Regresi 19 modul melalui unittest discover per berkas dengan empat proses terisolasi selesai dalam 192,5 detik. Dari 204 tes, 203 lulus dan test_file_symlink dilewati karena izin symlink Windows tidak tersedia.
- Replay P3.3, P4.1–P4.3 dan P5.1–P5.4 beserta uji batas lulus. Dua hash Markdown P4.1 dan payload tiga HTML P4.2–P4.3 diselaraskan setelah memeriksa struktur inti S003 dan bukti sebelumnya. Tidak ada render SVG atau pengujian browser ulang. Validasi paket Skill Creator dan pemeriksaan dokumen P0.2 serta P0.4 lulus. Ke-26 kasus penerimaan produk tetap NOT_RUN.

Jev melalui OpenRouter tidak dapat dihubungi karena kredensial tidak tersedia. Tidak ada model pengganti. Berikutnya P5.5 untuk laporan per lapisan, tabel kontrak API, ERD dan sequence diagram sesuai bukti serta pemeriksaan ulang H01–H12.
