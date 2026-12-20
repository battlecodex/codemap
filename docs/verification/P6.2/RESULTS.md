# P6.2 · Analisis dampak usulan perubahan

19 Desember 2026 · Lulus pada fixture sintetis · [Kontrak](../../contracts.md) · [Handoff](../../../HANDOFF.md)

## Hasil yang dapat diperiksa

`/read-codebase impact "emit_audit" --at S001` memilih satu graph structural atau deep. Tanpa `--at`, kueri memakai snapshot aktif. Status `PLANNED` dan `applied=false` menandai usulan. Pemeriksaan bersifat hanya baca. Perintah ini tidak menjalankan aplikasi atau tes target.

| Skenario S001 saat S002 aktif | Pemanggil langsung | Pemanggil transitif | Kontrak dan kandidat | Bukti unik |
|---|---|---|---|---:|
| [Audit](example/audit.md) · `emit_audit` | `list_tickets` | `test_list` lewat `list_tickets` | GET /tickets, Board dan record_audit | 31 |
| [Penyimpanan](example/storage.md) · `desk/storage.py::change` | `create` | `test_post` lewat `create` | POST /tickets, TicketForm dan record | 51 |

Kedua laporan memisahkan dua kandidat tes. `tests/test_api.py` punya jalur panggilan ke target. `tests/test_import.py` hanya mengimpor target dan perlu diperiksa dulu. File kedua berisi pemicu kegagalan sintetis. Penanda privat tidak muncul di indeks maupun respons. Cakupan tes dan perilaku saat aplikasi berjalan tetap belum diketahui.

## Bukti dan batas analisis

- [Penelusuran](../../../skills/read-codebase/scripts/impact.py) mencari satu jalur terpendek per pemanggil melalui relasi `calls`. Penelusuran kedua mencatat binding lain seperti akses ORM. Referensi impor dicatat terpisah. Nama tes yang mirip saja tidak menghasilkan kandidat.
- [Batas komunikasi](../../../skills/read-codebase/scripts/impact_boundaries.py) memisahkan kontrak, klien HTTP dan worker. Analisis dari sisi `saveTicket` mengidentifikasi `TicketForm.submit` sebagai pemanggil lokal dan kontrak backend sebagai kandidat pemeriksaan kompatibilitas. Dua endpoint yang sama menghasilkan `ambiguous_endpoint` tanpa memilih salah satu.
- [Replay](check_impact.py) membuat S001 dengan `deep`, menghapus satu panggilan dari fixture dan memproses satu file saat `update` ke S002. Setelah file handler dihapus dari direktori sementara, S001 masih memberi bukti yang sama. S002 tidak lagi mengaitkan target ke API atau klien HTTP. Pada contoh audit, deklarasi penerbit dan worker tetap ada. Pengiriman pesan belum terbukti.
- Replay memeriksa hash graph, bukti tiap jalur dan kesamaan [Markdown](../../../skills/read-codebase/scripts/impact_report.py) dengan kedua contoh. Kueri berjalan dengan `-I -B -S`. Keadaan input dan indeks tetap sama sebelum dan sesudah kueri.
- [Tes](../../../tests/test_impact.py) mencakup siklus, nama ambigu, alias, modul, kelas, penghapusan simbol dan diff dua arah. Setelah penghapusan di S004, bukti pemanggil tetap mengacu ke S003. Graph lama yang kekurangan data event tetap menampilkan panggilan lokal dengan diagnostik.
- Batas per penelusuran adalah 12 langkah, 10.000 kunjungan relasi dan 100 pemakai. Dari 105 pemanggil, 100 ditampilkan dalam JSON dengan `truncated=true` dan hasil yang konsisten saat diulang. Markdown menampilkan hingga 20 entri per bagian dan 30 usulan pemeriksaan. Panggilan dinamis, perantara ekspor dan file yang dikecualikan bisa luput. Hasil kosong tidak menjamin perubahan aman.

## Verifikasi lokal

| Pemeriksaan | Hasil |
|---|---|
| Tes P6.2 | 11 lulus dalam 58,007 detik. Replay audit dan penyimpanan cocok dengan contoh tersimpan |
| Regresi Python | 22 modul dalam empat proses paralel, 239,62 detik. 232 lulus, 0 gagal, 1 dilewati dari 233 termasuk P6.2 |
| Pemeriksaan ulang inventaris | 15 lulus. `test_file_symlink` dilewati karena hak membuat symlink Windows tidak tersedia |
| P3.3 dan P4.1–P4.3 | Timeline, Markdown diagram dan contoh HTML cocok. Render SVG tidak diuji ulang |
| P5.1–P5.5 dan P6.1 | Replay lapisan, uji batas, H01–H12 dan dua contoh flow lulus |
| P0.2 dan P0.4 | Pemeriksaan dokumen lulus. 26 pasangan penerimaan belum dijalankan sebagai uji produk oleh pemeriksa tersebut |
| Skill Creator | `quick_validate.py` lulus |

Jalankan dari root repositori dengan lingkungan parser proyek. Perintah regresi penuh di bawah menjalankan modul secara berurutan.

```powershell
.venv\Scripts\python.exe -I -B -m unittest discover -s tests -p test_impact.py -v
.venv\Scripts\python.exe -I -B docs/verification/P6.2/check_impact.py
.venv\Scripts\python.exe -I -B -m unittest discover -s tests
.venv\Scripts\python.exe -I -B docs/verification/P5.5/check_history.py
.venv\Scripts\python.exe -I -B docs/verification/P6.1/check_flows.py
```

Semua data contoh dibuat secara lokal. Tidak ada pengujian terhadap proyek pengguna. Kredensial OpenRouter tidak tersedia sehingga tidak ada penilaian Jev atau model pengganti. Integrasi perintah pada host belum diuji. Tahap berikutnya P6.3 mencakup `ask` dan `verify`.
