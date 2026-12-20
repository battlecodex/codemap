# P6.1 · Penelusuran flow dan snapshot deep

19 Desember 2026 · [Kontrak](../../contracts.md) · [Contoh daftar tiket](example/tickets.md) · [Contoh form](example/form.md) · [Handoff](../../../HANDOFF.md)

## Yang teramati

[Replay terisolasi](check_flows.py) membuat dua proyek sintetis terpisah. Setiap proyek dimulai dengan deep S001 dan ekspor eksternal, diikuti satu perubahan, update S002 dan deep independen pada direktori indeks lain. Graph dan flows dari update sama dengan hasil pembacaan independen. Setelah berkas yang berubah dihapus dari input, kueri S001 dan S002 masih menghasilkan alur masing-masing tanpa perubahan hash atau mtime pada input maupun indeks. Contoh Markdown memakai S001 saat S002 aktif.

| Proyek | Jalur kandidat S001 | Alternatif dan batas bukti |
|---|---|---|
| [Tiket C](../../../tests/ticket_fixture.py) | Board → loadTickets → GET /tickets → list_tickets → deklarasi require_user → fetch_rows → visible_rows → emit_audit → field items. Board mengakses response.items. | Admin mendapat assignment rows. Setelah kondisi admin gagal, cabang member menyaring owner menurut user.id. Jika keduanya gagal, assignment berupa daftar kosong. Handler autentikasi tidak tersedia. Klien memiliki guard 401. Consumer record_audit dicatat terpisah. |
| [Form](../../../tests/layers_fixture.py) | onSubmit → saveTicket → kandidat POST /tickets → create → change → operasi data dan cache → lokasi publish. | Guard UI, penolakan 403 di dependency member, exception dan rollback terpisah. Worker record hanyalah kandidat untuk tickets.audit. Tidak ada consumer yang cocok untuk tickets.missing. |

S002 pada tiket C mengganti nama field hasil dari items ke results. S002 pada form mengganti kode error 403 ke 409. Kueri historis tetap menyebut items dan 403. Pencocokan method dan path bersifat inferensi. Alur tidak membuktikan tujuan deployment, otorisasi, keberhasilan transaksi, pengiriman, konsumsi atau urutan runtime.

## Perubahan

- [Ekstraksi kontrol](../../../skills/read-codebase/scripts/control.py) menghasilkan fakta khusus deep untuk cabang Python sederhana, bentuk return, catch, guard status klien dan akses map yang dikenali. Tidak ada evaluasi nilai atau eksekusi kode aplikasi.
- [Baseline](../../../skills/read-codebase/scripts/baseline.py) membangun proyeksi sebelum publikasi. Profil deep mendukung update, penggunaan ulang sintaks, ekspor laporan dan diff struktur inti. Berpindah depth menghasilkan perbandingan terbatas. Snapshot structural sebelumnya tetap dapat dibaca tanpa migrasi.
- [Pemilih](../../../skills/read-codebase/scripts/flow.py), [penelusuran](../../../skills/read-codebase/scripts/flow_trace.py) dan [Markdown](../../../skills/read-codebase/scripts/flow_report.py) membaca fakta dari graph versi terpilih. Kueri tidak menyimpan teks permintaan. Pemilihan ambigu menghasilkan daftar kandidat. Penelusuran berulang dibatasi.
- [Tes](../../../tests/test_flow.py) mencakup kedua kasus, ketidakpastian akses, benturan endpoint, error parsing sebelum commit, profil, batas 20 alur, integritas bukti, siklus dan penanda privat. Pengujian memakai salinan skill dan berkas sementara di root pengembangan.

## Reproduksi

Windows PowerShell, Python 3.12.10, lingkungan parser P2.1. Jalankan dari root skill. Kueri historis dalam replay memakai `-S`. Opsi `--save-example` hanya untuk menyegarkan dua contoh. Pustaka baru tidak diperlukan.

```powershell
.venv\Scripts\python.exe -I -B -m unittest discover -s tests -p test_flow.py -v
.venv\Scripts\python.exe -I -B docs/verification/P6.1/check_flows.py
.venv\Scripts\python.exe -I -B -m unittest discover -s tests
.venv\Scripts\python.exe -I -B docs/verification/P5.5/check_history.py
```

## Pemeriksaan dan batasan

- Enam tes awal gagal sebelum implementasi dengan NOT_IMPLEMENTED. Setelah jalur dasar lulus, review contoh menemukan perlunya mempertahankan syarat sebelumnya dalam rantai elif. Ekstraksi juga menahan interpretasi role tunggal untuk kondisi gabungan. Sembilan tes khusus P6.1 lulus dalam 74,093 detik setelah koreksi.
- Replay kedua contoh dan validasi Skill Creator lulus. Laporan tiket memuat 12 langkah, 5 alternatif, 1 kandidat consumer dan 37 bukti. Form memuat 16 langkah, 4 alternatif, 1 kandidat consumer dan 49 bukti.
- Regresi 21 modul melalui unittest discover per berkas pada empat proses selesai dalam 235,89 detik. Dari 221 tes, 220 lulus dan test_file_symlink dilewati karena izin symlink Windows tidak tersedia. Putaran tersebut mencakup delapan tes flow. Setelah perubahan terbatas pada ekstraksi kontrol dan penelusuran flow, seluruh modul flow dijalankan ulang dengan tambahan satu tes kondisi gabungan.
- Replay P0.2, P0.4, P3.3, P4.1–P4.3 dan P5.1–P5.5 lulus termasuk H01–H12 untuk relasi lintas lapisan. Pemeriksaan P0.4 hanya memvalidasi dokumen. Ke-26 kasus penerimaan produk belum dijalankan sebagai uji penerimaan. Render SVG dan interaksi browser tidak diulang.
- Cakupan awal terbatas pada titik masuk FastAPI dan pola TS/TSX serta Python yang sudah dikenali. Frasa Indonesia dan Inggris yang dipetakan hanya sebagian. Gunakan method dan path eksplisit bila ragu. Hubungan dengan worker mengikuti bukti P5.4. Ini belum merupakan analisis semua jalur kontrol atau semua pengecualian.
- Jev tidak tersedia karena kredensial OpenRouter tidak ditemukan. Tidak ada penggantian model. P6.2 selanjutnya menangani impact.
