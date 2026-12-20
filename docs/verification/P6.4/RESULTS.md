# P6.4 · INDEX per versi dan serah terima

19 Desember 2026 · [Kontrak](../../contracts.md) · [Panduan agent](../../../skills/read-codebase/SKILL.md) · [Handoff](../../../HANDOFF.md)

## Hasil

Dua salinan paket skill di folder terpisah memakai sumber sintetis dan penyimpanan SQLite lokal yang sama. Salinan pertama menerbitkan S001 dengan `deep --save-reports`. Salinan kedua memakai proses baru tanpa paket parser untuk `index --at S001`, `ask` dan `flow`. Sesi kedua juga bisa membuka versi tanpa ekspor.

| Artefak | Perilaku yang diperiksa |
|---|---|
| [INDEX.md](example/INDEX.md) | Ekspor historis S001, 2.850 byte. Identitas, cakupan, rute, dependensi, alur dan lokasi bukti. report.json tetap lengkap |
| [Pembukaan ulang](example/reopened.md) | 2.673 byte. Pemeriksaan sumber berhasil dan ringkasan boleh dipakai untuk S001. Isi ekspor yang diganti tidak memengaruhi hasil kueri |
| [Pembatalan](example/invalidated.md) | 1.059 byte. Perubahan satu file kebijakan membuat ringkasan null. Dua modul yang tidak diedit, service/routes.py dan service/app.py, muncul sebagai kandidat terdampak |

Ukuran diukur sebelum normalisasi. [Replay](check_onboarding.py) mengganti ID proyek dan kunci ringkasan dengan `PROJECT` dan `SUMMARY_KEY` pada contoh karena direktori sementara berubah. Kedua nilai asli dicocokkan dengan hasil kueri saat pengujian. Hash graph, manifest dan konfigurasi tetap apa adanya.

Setelah update, S002 hanya memproses ulang service/policy.py. Kunci ringkasan berubah dan jawaban aktif tidak lagi memuat aturan lama. `ask "Siapa boleh melihat tiket?" --at S001` tetap mengembalikan konteks historis yang sama. Isi dan waktu modifikasi laporan S001 tidak berubah. Update tanpa perubahan berikutnya menghasilkan ID berbeda dengan kunci yang sama.

## Uji sesi baru

Agent Codex tanpa riwayat percakapan memakai [fixture tiket C](../../../tests/ticket_fixture.py) dan petunjuk dalam skill. Pertanyaan acuan menanyakan siapa yang boleh melihat tiket, apakah pengguna anonim pasti menerima 401, dan apakah audit pasti sampai ke worker.

- Agent mengidentifikasi admin melihat semua baris yang diambil, member hanya baris milik sendiri dan role lain mendapat daftar kosong. Bukti S001 ada di service/routes.py baris 8–13 dan service/policy.py baris 1–8.
- Agent menahan kesimpulan tentang 401. Dependensi require_user belum terurai dan penanganan 401 di klien tidak membuktikan perilaku server.
- Agent menemukan penerbit dan kandidat konsumen tickets.listed tanpa mengklaim pesan terkirim. Aplikasi tidak dijalankan. Agent tersebut tidak menerima kunci lama. Pencocokan kunci lintas versi diperiksa oleh replay dan tes otomatis.

[11 tes P6.4](../../../tests/test_onboarding.py) juga memeriksa konflik dokumentasi, rute dinamis, cabang 403 dan rollback, sumber hilang, inventaris tidak lengkap, objek rusak, perbedaan profil dan lane, identitas Git tidak diketahui, karakter Unicode serta batas keluaran. Ini pengujian lokal dengan Codex dan salinan CLI terpisah. Integrasi enam host masih belum diuji.

## Implementasi dan biaya

[Pembuka indeks](../../../skills/read-codebase/scripts/onboarding.py) menyusun pratinjau berdasarkan objek yang sudah diverifikasi. Batas JSON untuk summary adalah 6.144 byte. INDEX.md maksimal 8.192 byte. Ekspor hanya dipicu oleh --save-reports. Kunci bergantung pada proyek, lane, versi format, hash seluruh inventaris, profil dan graph. Perubahan berkas di luar jalur pemanggilan juga dapat membatalkan ringkasan. Ini pilihan konservatif untuk dependensi yang belum terikat.

[Verifikasi](../../../skills/read-codebase/scripts/verify.py) tidak memerlukan parsing AST baru. Kueri index tetap memuat graph dan membaca isi file yang memenuhi syarat dua kali pada jalur normal. [Penelusuran balik](../../../skills/read-codebase/scripts/changes.py) menyajikan sampel modul terdampak dari graph tersimpan. Biaya I/O pada proyek besar masih perlu diukur pada P7.

## Pengujian dan reproduksi

Windows 11 build 26300, Python 3.12.10 64-bit, tree-sitter 0.27.0 dan tree-sitter-typescript 0.23.2. Fixture deterministik lokal tanpa seed acak. Jalankan perintah berikut dari root pengembangan.

```powershell
.venv\Scripts\python.exe -I -B -m unittest discover -s tests -p test_onboarding.py -v
.venv\Scripts\python.exe -I -B docs/verification/P6.4/check_onboarding.py
.venv\Scripts\python.exe -I -B docs/verification/P6.1/check_flows.py
.venv\Scripts\python.exe -I -B docs/verification/P6.2/check_impact.py
.venv\Scripts\python.exe -I -B docs/verification/P6.3/check_evidence.py
.venv\Scripts\python.exe -I -B -m unittest discover -s tests
```

- Sebelum implementasi, sembilan tes awal gagal dengan INVALID_ARGUMENT. Setelah implementasi dan penambahan dua kasus, seluruh 11 tes P6.4 lulus.
- Regresi pertama atas 23 modul sebelumnya dijalankan per modul dengan empat proses paralel selama 276,77 detik. Dua tes operasi menemukan bahwa ekspor inventory mencoba membaca graph yang tidak ada. Pembacaan simpul sekarang dilakukan setelah pemeriksaan profil. Replay P6.1 juga mendeteksi hilangnya bagian Static flows. INDEX kini memuat jumlah langkah, alternatif, kandidat konsumen dan petunjuk membuka alur.
- Uji ulang modul operations, flow, onboarding, resolution dan structural memakai tiga proses paralel, 54 tes lulus dalam 79,81 detik. Total hasil terakhir per modul untuk 24 modul adalah 257 tes, 256 lulus, 0 gagal dan 1 dilewati. Pemeriksaan ulang test_file_symlink mengonfirmasi hak symlink Windows tidak tersedia. Perintah terakhir di atas adalah padanan berurutan untuk regresi penuh.
- Replay P3.3, P4.1–P4.3, P5.1–P5.5 dan P6.1–P6.4 lulus setelah perbaikan. Render SVG tidak diuji ulang. Replay P6.4 terakhir mencocokkan tiga contoh dalam 9,453 detik.

Validasi Skill Creator lulus. Pemeriksaan dokumen P0.2 dan P0.4 lulus. Status uji produk 26 pasangan penerimaan tetap NOT_RUN. Kredensial OpenRouter tidak tersedia. Tidak ada penilaian Jev atau model pengganti. Tidak ada publikasi GitHub.

Tahap berikutnya P7.1 menyiapkan generator fixture deterministik.
