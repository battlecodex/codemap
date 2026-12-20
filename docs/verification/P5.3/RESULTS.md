# P5.3 · Deklarasi database dan akses data

19 Desember 2026 · [Kontrak](../../contracts.md) · [Contoh S001](example/database.md) · [Handoff](../../../HANDOFF.md)

## Yang berhasil ditelusuri

[Fixture tiket](../../../tests/database_fixture.py) menghasilkan 18 fakta dan 25 bukti pada S001. [Replay](check_database.py) membaca S001 setelah S002 aktif dan file model dihapus dari direktori kerja sintetis. Query tidak mengubah sumber, indeks atau pilihan versi.

| Pertanyaan | Bukti pada S001 |
|---|---|
| Model apa yang dideklarasikan? | `desk/models.py` L5–11 memetakan User ke users dan Ticket ke tickets. Terdapat tiga kolom yang dikenali, dua di antaranya primary key eksplisit. |
| Bagaimana kedua model terhubung? | L10 berisi foreign key `tickets.owner_id` ke `users.id`. L11 mendeklarasikan relationship `owner` ke User. Keduanya dicatat terpisah. |
| Apa isi migrasi? | `versions/001.py` L4–5 memuat create_table dalam upgrade. L7 memuat drop_table dalam downgrade. Tidak ada bukti migrasi pernah dijalankan. |
| Apa kaitannya dengan backend? | Endpoint sintetis GET /tickets memanggil load. Target panggilan backend sama dengan ID fungsi sumber read di `desk/storage.py` L9. Keduanya dari S001. |
| Apa yang ditulis? | `desk/storage.py` L15–16 memuat update dan add. L14, L17 dan L20 menunjukkan begin, commit dan rollback pada cabang kode. Hasil commit tidak diketahui. |
| Apa yang diketahui tentang cache? | `desk/storage.py` L6, L10 dan L18 berisi kandidat Redis get, set dan delete. Tidak ada pemeriksaan isi cache atau nilai kunci. |

Pada S002 nama tabel model berubah dari `tickets` menjadi `issues`. Update memakai ulang tiga dari empat file, mengikat ulang akses data ke `issues` dan mempertahankan tabel `tickets` pada fakta migrasi. Ini perbedaan antarfile sumber. Field `live_schema` tetap null. Tidak ada perintah yang menyimpulkan tabel mana yang tersedia di database aktif.

## Implementasi

- [Visitor Python](../../../skills/read-codebase/scripts/python_structure.py) menyediakan ID fungsi, metode dan kelas. [Pengumpul sintaks](../../../skills/read-codebase/scripts/database_syntax.py) memeriksa sebagian pola Python SQLAlchemy, Alembic, redis-py dan functools dari AST yang sudah tersedia. Tidak perlu library aplikasi untuk mengekstrak atau membaca laporan.
- [Structure](../../../skills/read-codebase/scripts/structure.py) membekukan fakta sintaks per file dan [resolver database](../../../skills/read-codebase/scripts/database.py) mengikat ulang nama model, alias, kolom dan tabel. Target yang tidak unik tetap UNKNOWN. Tidak ada edge graph inti yang dibuat hanya karena nama cocok. [Penyimpanan](../../../skills/read-codebase/scripts/snapshot_store.py) memvalidasi sumber, target dan referensi bukti.
- [CLI](../../../skills/read-codebase/scripts/read_codebase.py) menyediakan `database` dan `database --at S001` melalui [query](../../../skills/read-codebase/scripts/graph_query.py) dan [Markdown](../../../skills/read-codebase/scripts/reports.py). Snapshot struktural lama memberi DATABASE_UNAVAILABLE. Update pertama dari profil lama memerlukan satu parse penuh, termasuk jika belum ada file Python. Versi berikutnya tetap dapat membandingkan penambahan file Python pertama dan penghapusan terakhir.
- Pola referensi diperiksa lewat Context7 dan dokumentasi [SQLAlchemy ORM](https://docs.sqlalchemy.org/en/20/orm/quickstart.html), [operasi Alembic](https://alembic.sqlalchemy.org/en/latest/ops.html) dan [redis-py](https://redis.io/docs/latest/develop/clients/redis-py/). Pengujian produk menggunakan fixture lokal, tanpa menjalankan layanan.

## Reproduksi

Windows PowerShell, Python 3.12.10. Gunakan [lingkungan struktural](../P2.1/RESULTS.md) untuk regresi TS dan TSX. Replay database menjalankan helper dengan `-I -B -S`. Semua fixture perubahan berada di direktori sementara dalam root pengembangan.

```powershell
.venv\Scripts\python.exe -I -B -m unittest discover -s tests -p test_database.py -v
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

- Tujuh skenario awal gagal sebelum fitur tersedia. Setelah implementasi awal, tes lanjutan menemukan bahwa `query(...).delete()` diklasifikasikan sebagai baca, pembentukan query ikut dihitung dan `select(Ticket.id)` kehilangan tabel. Setelah koreksi, [sepuluh tes database](../../../tests/test_database.py) lulus dalam 45,386 detik. Cakupan termasuk AsyncSession, sessionmaker, alias, method kelas, schema migrasi, query dinamis, ambiguitas foreign key, cache, kerusakan bukti dan snapshot lama.
- [Replay](check_database.py) membandingkan Markdown dengan [contoh](example/database.md) dan memastikan penanda sintetis dari .env, berkas SQLite tiruan dan cache tidak terdapat pada stdout atau berkas indeks. Gunakan `--save-example` hanya untuk menyegarkan contoh. Tes SQL memeriksa penanda di literal klausa WHERE.
- Regresi akhir atas 18 modul menggunakan unittest discover per berkas pada empat proses terpisah dalam 211,24 detik. Dari 194 tes, 193 lulus dan test_file_symlink dilewati karena izin symlink Windows tidak tersedia. Validasi paket skill lulus.
- P0.2 dan pemetaan dokumen P0.4 lulus. Sebanyak 26 kasus penerimaan produk tetap NOT_RUN. Timeline P3.3 dan replay P5.1 serta P5.2 lulus. Dua hash di contoh Markdown P4.1 dan data di tiga HTML P4.2–P4.3 diperbarui. Struktur inti S003 tidak berubah. Markdown serta HTML cocok dengan ekspor CLI. Render SVG dan interaksi browser tidak diulang.

## Batas dan tindak lanjut

Analisis ini terbatas pada pola Python yang didukung. Tipe yang diteruskan lewat wrapper, pemanggilan tidak langsung, relasi kompleks, beberapa tabel dalam satu statement, SQL dinamis, file SQL terpisah, urutan revisi dan perubahan implisit ORM belum tercakup lengkap. Alur kontrol dan hasil transaksi tidak dievaluasi. Simbol, pola SQL yang diproyeksikan menjadi nama tabel, path dan laporan tetap data privat. Bandingkan dua query database secara eksplisit. Diff P3 belum membandingkan skema.

Jev melalui OpenRouter tidak tersedia karena kredensial tidak ditemukan. Tidak ada model pengganti. P5.4 berikutnya memetakan event, queue, worker, retry dan layanan eksternal.
