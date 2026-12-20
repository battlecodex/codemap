# P7.1 · Generator fixture deterministik

19 Desember 2026 · [Spesifikasi](../../fixtures.md) · [Matriks JSON](matrix.json) · [Handoff](../../../HANDOFF.md)

## Yang diverifikasi

[Generator](../../../tests/benchmark_fixture.py) menghasilkan 100, 1.000 atau 10.000 modul Python atau TypeScript. Seed acuan 71. Kombinasi tiga ukuran, dua bahasa dan lima bentuk menghasilkan 30 konfigurasi. [Pemeriksa](check_fixtures.py) menulis dua salinan per konfigurasi di direktori sementara berbeda, membandingkan nama dan byte setiap file, lalu menyusun kembali relasi dari teks sumber tanpa menjalankan aplikasinya. Seluruh 30 pasangan sama. Total 222.000 file dibuat bergiliran. Hanya metadata dan hash yang disimpan.

| Bentuk | Impor pada 100 file | Impor pada 1.000 file | Impor pada 10.000 file | Kedalaman maksimum | Pemakai terbanyak untuk satu modul pada 10.000 file |
|---|---:|---:|---:|---:|---:|
| baseline | 180 | 1.800 | 18.000 | 4 | 13 |
| sparse | 90 | 900 | 9.000 | 4 | 3 |
| dense | 540 | 5.400 | 54.000 | 4 | 41 |
| deep | 180 | 1.800 | 18.000 | 32 | 11 |
| shared | 180 | 1.800 | 18.000 | 4 | 7.200 |

Setiap angka berlaku per bahasa. Pada shared, 7.200 dari 9.000 modul pengimpor bergantung langsung pada m00000. Membandingkan shared dengan baseline mempertahankan jumlah file, impor, panggilan dan kedalaman maksimum. Graph tidak memiliki siklus, impor dinamis, layanan eksternal atau campuran bahasa dalam satu folder.

## Pemeriksaan melalui CLI

[Tes rutin](../../../tests/test_benchmark_fixture.py) menjalankan profil structural pada seluruh 10 konfigurasi berukuran 100 file. [Tes tambahan](check_reader.py) menjalankan profil yang sama pada Python deep dan TypeScript shared masing-masing 1.000 file. Hasil aktual dibandingkan dengan acuan menurut jenis relasi, modul, nama simbol asal dan tujuan serta jumlah kemunculan.

| Jenis relasi | Acuan | Cocok | Salah tambah | Terlewat |
|---|---:|---:|---:|---:|
| declares | 3.000 | 3.000 | 0 | 0 |
| imports | 5.940 | 5.940 | 0 | 0 |
| calls | 5.940 | 5.940 | 0 | 0 |

Precision dan recall setiap jenis sebesar 1,00 pada 12 input sederhana ini. Hasil tersebut tidak menunjukkan tingkat akurasi aplikasi nyata. Pada 10.000 file, semua topologi diperiksa dari sumber yang ditulis. CLI diuji dengan profil inventory pada Python dense. Pemeriksaan membandingkan hash manifest dengan byte file serta memastikan isi dan waktu modifikasi input tetap sama. Pembacaan structural 10.000 file, durasi per skenario dan target performa merupakan pekerjaan berikutnya.

## Reproduksi

Windows 11 build 26300, Python 3.12.10 64-bit, tree-sitter 0.27.0, tree-sitter-typescript 0.23.2. Generator hanya memakai pustaka standar. Integrasi TypeScript memerlukan lingkungan parser proyek. Jalankan dari root pengembangan.

```powershell
.venv\Scripts\python.exe -I -B -m unittest discover -s tests -p test_benchmark_fixture.py -v
.venv\Scripts\python.exe -I -B docs/verification/P7.1/check_reader.py
.venv\Scripts\python.exe -I -B docs/verification/P7.1/check_fixtures.py
.venv\Scripts\python.exe -I -B -m unittest discover -s tests
```

Untuk pemeriksaan cepat, perintah pertama mereproduksi hash seluruh matriks di memori dan menjalankan tes CLI kecil. Perintah ketiga melakukan replay fisik penuh. Matriks awal dibuat dengan menambahkan `--save-example` ke perintah ketiga. Gunakan opsi itu hanya untuk pembaruan acuan yang disengaja. Pemeriksaan biasa tidak menulis ulang matriks. Perintah terakhir adalah padanan berurutan untuk regresi seluruh modul.

## Hasil eksekusi lokal

- Replay fisik beserta pemeriksaan pasangan selesai dalam 504,39 detik. Waktu ini mencakup pembuatan dan pembersihan direktori sementara serta berjalan bersamaan dengan pengujian lain. Jangan pakai sebagai waktu pemindaian skill.
- Tes awal gagal karena modul generator belum tersedia. Dalam uji tambahan pertama, pemeriksa membandingkan digest biner di disk dengan teks heksadesimal dari manifest. Proses lama dihentikan saat menyusun perbedaan besar dan direktori sintetisnya dibersihkan. Pemeriksa sekarang menyamakan format dan berhenti di path pertama yang berbeda.
- Seluruh delapan tes generator lulus dalam 14,001 detik. Tiga pemeriksaan tambahan melalui CLI lulus dalam 55,836 detik setelah koreksi.
- Regresi 24 modul lama dengan empat proses paralel selesai dalam 262,22 detik. Hasil gabungan dengan modul generator mencakup 265 tes, 264 lulus, 0 gagal dan 1 dilewati. Tes tambahan skala besar dilaporkan terpisah. `test_file_symlink` dilewati karena hak membuat symlink Windows tidak tersedia. Validasi Skill Creator lulus.

Seluruh pengujian memakai input sintetis. Tidak ada perubahan pada kode runtime skill. Kredensial OpenRouter tidak tersedia sehingga penilaian Jev tidak dilakukan dan tidak ada model pengganti. Tahap selanjutnya P7.2.
