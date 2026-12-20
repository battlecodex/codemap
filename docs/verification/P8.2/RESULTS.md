# P8.2 · Instalasi di profil simulasi

20 Desember 2026 · Windows · Python 3.12.10 · Lulus pada tingkat installer.

[Panduan instalasi](../../host-adapters.md#instalasi-terkelola) · [Installer](../../../adapters/install.py) · [Tes](../../../tests/test_install.py) · [Log installer](installer.txt) · [Profil gabungan](coexistence.txt) · [Validasi paket](validation.txt) · [Regresi](regression.txt)

## Pengujian

Setiap kasus menggunakan direktori sementara dalam ruang kerja, termasuk nama dengan spasi dan Unicode. Tidak ada konfigurasi pengguna asli yang dipasang atau diubah. Proyek contoh privat tidak digunakan. ZIP P8.1 dan helper runtime tetap sama.

| Skenario | Claude Code | Codex | Antigravity | Kiro | OpenCode | Hermes |
|---|---|---|---|---|---|---|
| Pratinjau, instalasi bersih, pemasangan ulang tanpa penulisan | Lulus | Lulus | Lulus | Lulus | Lulus | Lulus |
| Upgrade dari revisi sintetis dan pengulangan upgrade | Lulus | Lulus | Lulus | Lulus | Lulus | Lulus |
| Alias pengguna tetap utuh dan pemicu lengkap diterima helper | Lulus | Lulus | Lulus | Lulus | Lulus | Lulus |
| Skill asing dan perubahan lokal menghentikan operasi | Lulus | Lulus | Lulus | Lulus | Lulus | Lulus |
| Uninstall, pemasangan kembali dan diff S001 ke S002 | Lulus | Lulus | Lulus | Lulus | Lulus | Lulus |

- Revisi lama dibuat dari salinan lokal dengan instruksi berbeda dan perubahan command OpenCode. Installer lama dan baru masing-masing menggunakan ZIP hasil build sendiri. `install` pada revisi berbeda meminta `upgrade`. Tes memastikan pratinjau dan pemasangan ulang identik menjaga hash serta waktu modifikasi berkas.
- Tiap profil memiliki contoh alias `/read` dan `/update` dalam bentuk skill, berkas command dan konfigurasi sintetis. Adapter menolak kedua alias tanpa membuat indeks. Pemicu lengkap menghasilkan S001 sebelum upgrade dan S002 sesudahnya. Tes membandingkan hash serta waktu modifikasi seluruh isi penyimpanan sebelum dan sesudah uninstall. Sesudah memasang kembali, `diff S001 S002` berhasil.
- OpenCode melibatkan dua tujuan. Command pengguna yang sudah ada menghentikan pemasangan sebelum pembuatan skill. Kegagalan buatan saat menerbitkan command mengembalikan keadaan berkas awal untuk pemasangan bersih dan upgrade, termasuk versi skill dan command sebelumnya.
- Kontrol negatif mencakup ZIP rusak, hardlink, junction Windows, transaksi tertinggal, catatan instalasi rusak, berkas hilang dan berkas tambahan. Berkas tambahan ditolak sebelum isinya dibaca. Bila pemulihan terhalang, simpan transaksi untuk pemeriksaan manual.
- [Pemeriksaan gabungan](check_coexistence.py) memasang keenam ZIP dari `dist` di satu profil, melepas satu per satu dan memeriksa keberadaan skill lain serta command OpenCode setelah setiap langkah. Tidak ada file tersisa setelah langkah terakhir. Folder induk bersama boleh tetap ada.
- Validator Skill Creator dan pengujian helper dari hasil ekstraksi P8.1 lulus kembali. Tes instalasi mula-mula gagal karena modul installer belum tersedia. Delapan tes instalasi lulus setelah implementasi.

## Reproduksi

Gunakan interpreter lokal dan dependensi yang dijelaskan dalam [hasil P8.1](../P8.1/RESULTS.md). Jalankan dari root pengembangan. Tes installer membangun paket sementara sendiri. Untuk pemeriksaan gabungan, buat `dist` bila belum ada dengan `python -I -B adapters/build_packages.py`. Jika sudah ada, pastikan isinya sesuai checkout.

```powershell
.venv\Scripts\python.exe -I -B -m unittest discover -s tests -p test_install.py -v
.venv\Scripts\python.exe -I -B docs/verification/P8.2/check_coexistence.py
```

Regresi lengkap berjalan per modul dengan tiga pekerja. Dari 296 tes dalam 31 modul, 295 lulus, satu dilewati dan tidak ada yang gagal. Durasi 192,25 detik. `test_file_symlink` memerlukan hak membuat symlink file di Windows yang tidak tersedia. Tes junction direktori tetap berjalan.

## Batas bukti

Hasil ini menguji berkas dan pemanggilan helper. Dukungan aplikasi asli, pemilihan skill lintas lokasi, alias bawaan, sesi baru dan penggunaan snapshot antarklien menunggu P8.3. Upgrade mensimulasikan revisi berbeda tanpa nomor rilis. Pengujian pemulihan menyimulasikan kegagalan I/O dan transaksi tertinggal. Jaminan atomik lintas dua tujuan, pemulihan otomatis saat listrik mati dan penulis eksternal bersamaan belum diuji. Kunci OpenRouter tidak tersedia sehingga tidak ada keputusan Jev atau model pengganti.
