# P7.4 · Privasi, batas direktori dan pemulihan

20 Desember 2026 · Windows 11 · Python 3.12 · Fixture sintetis · [Roadmap](../../../ROADMAP.md)

**Hasil** — Tidak ditemukan penanda rahasia atau instruksi sintetis dalam keluaran yang diperiksa. Tidak ada perubahan masukan oleh CLI yang terdeteksi. Browser membuka delapan laporan offline. Uji symlink file asli dilewati karena Windows menolak pembuatannya. Junction NTFS dan hardlink diuji langsung.

## Bukti

[Ringkasan CLI](audit.json) mencatat nama relatif artefak, jumlah baris SQLite, pemulihan, status tautan dan skor relasi. [Hasil Chrome](viewer.txt) mencatat versi dan hasil pengujian viewer. Fixture, database, HTML percobaan, keluaran CLI mentah dan lokasi absolut tidak disertakan.

| Kasus | Pemeriksaan | Hasil |
|---|---|---|
| File sensitif dan ignore | `.env`, `credentials.json`, aturan negasi, `ignored.py` | Tidak dibuka oleh CLI. Hanya enam file yang diharapkan masuk manifest |
| Rahasia dalam source | Literal sintetis dalam Python dan TypeScript, termasuk perubahan satu file | Nol penanda pada stdout, stderr, database dan ekspor yang diperiksa |
| Instruksi palsu | Instruksi upload dalam Markdown, komentar kode dan pernyataan Python yang akan gagal bila dijalankan | Tidak ada eksekusi kode target, proses anak atau akses socket yang teramati. Teks instruksi tidak disalin ke hasil |
| File besar dan rusak | TypeScript 1 MiB + 1 byte, byte NUL dan UTF-8 tidak valid | Satu pengecualian per kategori `oversize`, `binary` dan `encoding`. File terlalu besar tidak dibuka |
| Traversal path | Dua jalur output dengan segmen induk, salah satunya melalui tautan kembali ke target, dan ID snapshot tidak valid | Dua `UNSAFE_OUTPUT` dan satu `INVALID_ARGUMENT`. Tidak ada indeks dari panggilan yang ditolak |
| Batas direktori | Junction keluar, hardlink ke file luar dan pengalihan folder ekspor melalui junction | Hanya `ok.py` dipindai. Ekspor ditolak dengan `UNSAFE_OUTPUT`. File luar tidak berubah |
| Symlink file | Percobaan membuat symlink sungguhan, ditambah simulasi metadata pada [tes inventaris](../../../tests/test_inventory.py) | Windows mengembalikan 1314. Simulasi lolos. Perilaku symlink file asli perlu diuji di host yang mendukung |
| Manifest dan sintaks rusak | JSON tidak lengkap lalu deklarasi Python rusak | `INCOMPLETE_INVENTORY` dan `PARSE_ERROR`. S001 tetap aktif. Tidak ada snapshot parsial maupun laporan S002. Setelah perbaikan, S002 memakai ulang cache dan cocok dengan graph S001 |
| HTML berbahaya | Penanda penutup script, elemen gambar dan label panjang dimasukkan sebagai data oleh [pembuat kasus](../P4.4/build_cases.py) | Label tetap berupa teks pada tampilan tunggal dan berpasangan, desktop dan seluler. Tidak ada permintaan eksternal atau kesalahan halaman |

## Cakupan audit

[Pengawas](../../../tests/privacy_guard.py) menjalankan CLI asli dengan interpreter terisolasi. Enam kontrol positif memeriksa pemblokiran pembuatan socket, operasi tulis file, koneksi SQLite ke target, peluncuran subprocess, pembukaan file sensitif serta penelusuran folder luar. Tes socket berhenti pada pembuatan socket. Pengujian tidak mengubah jaringan Windows. Audit hook Python hanya mencakup peristiwa yang dipancarkan interpreter. Akses native di luar hook dan perilaku model pada enam host belum diuji.

[Fixture](../../../tests/privacy_fixture.py) membandingkan nama, waktu modifikasi dan hash isi sebelum serta setelah setiap operasi. Pemeriksa membaca byte file keluaran reguler setelah tiap perintah, melewati tautan dan memeriksa nilai JSON dengan escape Unicode. Ia juga memeriksa integritas SQLite dan nilai kolom pada enam tabel. Pada riwayat utama terdapat 3 run, 3 snapshot, 5 objek, 5 entri cache sintaks, satu identitas dan satu pointer. Pemeriksaan mencakup dua graph JSON, tiga INDEX Markdown, tiga report JSON, dua viewer HTML dan satu indeks SQLite. Tidak ada berkas log tambahan di riwayat utama. Cakupan log mencakup stdout, stderr dan catatan run tersimpan.

Update kosong memakai ulang graph. Setelah satu perubahan lokal, hanya satu file diparse ulang dan graph sama dengan pembacaan penuh pada indeks kontrol. Penanda ini menguji nilai dan lokasi tertentu. Nama simbol, identitas modul serta bukti relatif masih bisa memuat informasi privat. Perlakukan indeks dan ekspor sebagai data privat.

## Akurasi graph kecil

Daftar acuan dibuat manual dari lima modul Python, TypeScript dan TSX. Setiap relasi dibandingkan berdasarkan modul dan simbol pada kedua ujungnya. Tabel menghitung sembilan relasi unik sekali. S003 mengulang pemeriksaan dengan hasil sama. Precision memakai TP / (TP + FP) dan recall memakai TP / (TP + FN).

| Jenis | Benar (TP) | Tambahan (FP) | Hilang (FN) | Precision | Recall |
|---|---:|---:|---:|---:|---:|
| declares | 4 | 0 | 0 | 100% | 100% |
| imports | 2 | 0 | 0 | 100% | 100% |
| reexports | 1 | 0 | 0 | 100% | 100% |
| calls | 2 | 0 | 0 | 100% | 100% |

Cakupan skor terbatas pada empat jenis edge struktural fixture ini. Belum ada pengukuran akurasi lintas framework, endpoint, izin, database atau event pada tahap ini.

## Reproduksi dan regresi

Gunakan [panduan fixture](../../fixtures.md) bagian 10. Hasil perintah kedua dapat dibandingkan dengan [audit.json](audit.json). Status tautan bergantung pada sistem dan izin. Untuk browser gunakan langkah [P4.4](../P4.4/RESULTS.md) dengan `playwright-core` lokal. Sesi ini menggunakan versi 1.62.1 dan Chrome 159.0.8154.108 headless. Jalankan dari root pengembangan dengan folder `.p44-probe` baru. Variabel `$pw` berisi path instalasi lokal playwright-core.

```powershell
.venv\Scripts\python.exe -I -B -m unittest discover -s tests -p test_privacy.py -v
.venv\Scripts\python.exe -I -B tests/privacy_fixture.py
.venv\Scripts\python.exe -I -B docs/verification/P4.4/build_cases.py
node docs/verification/P4.4/check_ui.cjs $pw
.venv\Scripts\python.exe -I -B -m unittest discover -s tests
```

- [Tes P7.4](../../../tests/test_privacy.py) awalnya gagal karena fixture belum tersedia. Selama pengembangan, pengawas salah menganggap URI SQLite sebagai path relatif dan pemeriksa mengharapkan format judul INDEX yang keliru. Pemeriksa juga sempat mengikuti junction ekspor ke file umpan eksternal. Setelah koreksi, audit mengenali URI, memeriksa format yang sesuai dan tidak mengikuti tautan. Keenam tes terfokus lulus.
- Regresi 28 modul dijalankan dengan tiga proses paralel dalam 149,19 detik. Dari 278 tes, 277 lulus, 0 gagal dan satu dilewati, yaitu `test_file_symlink`. Perintah terakhir di atas adalah padanan berurutan. Validasi Skill Creator lulus.
- Kode runtime skill tidak berubah. Kredensial OpenRouter tidak tersedia sehingga penilaian Jev tidak dijalankan dan tidak ada model pengganti. Semua pengujian menggunakan input sintetis. Tahap berikutnya P7.5, pilot privat read-only bila tersedia.
