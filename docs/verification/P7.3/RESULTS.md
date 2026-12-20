# P7.3 · Waktu update dan biaya riwayat snapshot

19–20 Desember 2026 · TypeScript shared · seed 71 · profil structural · tanpa Git

**Target waktu satu file lokal belum tercapai.** Pada 10.000 file, median update 47,623 detik atau **85,1%** dari median baca awal 55,957 detik. Target di bawah 50% berarti kurang dari sekitar 27,98 detik dengan acuan ini. Semua update kosong berhasil memakai ulang cache dengan nol file diparse ulang. Median waktu update kosong tetap 46,395 detik.

Lima putaran masing-masing memuat sembilan operasi pada tiga ukuran, total 135 pengukuran. Baca awal selalu mulai dengan indeks kosong. Proses baru dipakai untuk setiap operasi. Urutan tetap dan rentang yang tumpang tindih membatasi perbandingan perubahan kecil dengan perubahan yang menjangkau banyak modul.

## Hasil lima putaran per ukuran

Setiap kolom menampilkan median dan rentang minimum–maksimum dalam tanda kurung bila berbeda setelah pembulatan. Satuan MiB memakai 1.048.576 byte. [Data agregat](summary.json) menyimpan angka dalam byte dan milidetik. Setiap tautan putaran membuka data mentah sembilan operasi pada satu riwayat baru.

### 100 file

Putaran [1](shared-100-1.json) · [2](shared-100-2.json) · [3](shared-100-3.json) · [4](shared-100-4.json) · [5](shared-100-5.json)

| Operasi | Detik | RAM puncak MiB | Baca MiB | Diparse | Indeks MiB | Konteks byte |
|---|---:|---:|---:|---:|---:|---:|
| Baca awal | 1,200 (1,028–1,450) | 32,0 (31,7–32,5) | 2,61 | 100 | 0,87 | 3.999 |
| Baca ulang | 1,223 (0,938–1,334) | 33,6 (33,5–33,9) | 4,36 | 100 | 0,87 | 4.313 |
| Update kosong | 1,168 (0,917–1,397) | 33,7 (33,6–34,1) | 4,36 | 0 | 0,87 | 4.351 |
| Satu file lokal | 1,030 (0,891–1,415) | 34,7 (34,4–34,9) | 3,92 | 1 | 1,32 | 4.354 |
| 1% file lokal | 1,221 (0,970–1,611) | 34,7 (34,3–35,0) | 3,92 | 1 | 1,76 | 4.354 |
| Modul bersama | 1,280 (1,058–1,778) | 34,9 (34,9–35,1) | 3,92 | 1 | 2,21 | 4.555 (4.555–4.556) |
| Konfigurasi global | 1,312 (0,925–1,765) | 33,4 (33,2–33,6) | 3,93 | 100 | 2,67 | 4.201 (4.201–4.202) |
| Diff S001 → S006 | 0,420 (0,323–0,548) | 25,6 (25,3–26,0) | 2,40 | 0 | 2,67 | 1.721 |
| Buka S001 | 0,322 (0,292–0,459) | 24,9 (24,8–25,2) | 1,95 | 0 | 2,67 | 1.767 |

### 1.000 file

Putaran [1](shared-1000-1.json) · [2](shared-1000-2.json) · [3](shared-1000-3.json) · [4](shared-1000-4.json) · [5](shared-1000-5.json)

| Operasi | Detik | RAM puncak MiB | Baca MiB | Diparse | Indeks MiB | Konteks byte |
|---|---:|---:|---:|---:|---:|---:|
| Baca awal | 5,383 (4,157–6,365) | 69,7 (69,0–69,8) | 2,87 | 1.000 | 8,21 | 4.011 |
| Baca ulang | 5,045 (4,783–6,781) | 75,3 (75,1–75,9) | 19,90 | 1.000 | 8,21 | 4.325 |
| Update kosong | 4,305 (4,213–6,464) | 80,5 (78,7–80,8) | 23,62 | 0 | 8,21 | 4.364 |
| Satu file lokal | 5,100 (4,649–6,616) | 83,5 (83,4–83,9) | 19,25 | 1 | 12,62 | 4.367 |
| 1% file lokal | 4,872 (4,203–5,889) | 83,6 (82,9–83,6) | 19,26 | 10 | 17,04 | 4.370 |
| Modul bersama | 5,051 (4,195–5,682) | 83,3 (82,8–83,4) | 19,26 | 1 | 21,46 | 4.570 |
| Konfigurasi global | 5,131 (4,612–6,515) | 77,8 (77,6–78,1) | 15,56 | 1.000 | 25,88 | 4.214 |
| Diff S001 → S006 | 0,851 (0,544–0,975) | 56,3 (55,7–56,5) | 10,33 | 0 | 25,88 | 1.991 |
| Buka S001 | 0,452 (0,343–0,595) | 43,4 (43,0–43,6) | 5,92 | 0 | 25,88 | 1.779 |

### 10.000 file

Putaran [1](shared-10000-1.json) · [2](shared-10000-2.json) · [3](shared-10000-3.json) · [4](shared-10000-4.json) · [5](shared-10000-5.json)

| Operasi | Detik | RAM puncak MiB | Baca MiB | Diparse | Indeks MiB | Konteks byte |
|---|---:|---:|---:|---:|---:|---:|
| Baca awal | 55,957 (43,550–70,423) | 409,0 (407,9–409,8) | 5,02 (5,02–5,06) | 10.000 | 81,60 | 4.023 |
| Baca ulang | 61,164 (44,547–74,908) | 450,2 (448,7–450,4) | 175,08 (175,04–175,09) | 10.000 | 81,60 | 4.337 |
| Update kosong | 46,395 (34,061–81,220) | 502,8 (501,2–504,3) | 212,51 (212,47–212,51) | 0 | 81,60 | 4.377 |
| Satu file lokal | 47,623 (33,852–81,592) | 560,8 (560,6–561,2) | 168,42 (168,39–168,44) | 1 | 125,71 | 4.380 |
| 1% file lokal | 43,059 (35,236–80,634) | 561,6 (560,0–561,9) | 168,41 (168,41–168,45) | 100 | 169,82 | 4.386 |
| Modul bersama | 40,257 (37,883–98,007) | 559,9 (559,4–560,3) | 168,42 (168,42–168,46) | 1 | 213,94 | 4.585 |
| Konfigurasi global | 49,210 (45,501–92,996) | 497,5 (496,4–498,3) | 131,02 (131,02–131,06) | 10.000 | 258,05 | 4.227 |
| Diff S001 → S006 | 4,168 (3,930–4,371) | 362,3 (361,3–362,9) | 89,73 | 0 | 258,05 | 2.426 |
| Buka S001 | 2,206 (1,752–2,865) | 234,3 (233,9–235,4) | 45,61 | 0 | 258,05 | 1.782 |

`Baca MiB` mengukur transfer baca proses Windows, termasuk impor Python, berkas sumber dan SQLite. Cache sistem bisa melayani pembacaan tersebut. RAM puncak adalah working set tertinggi tiap proses CLI. Konteks adalah panjang stdout Markdown yang tersedia untuk agent. Tidak ada pemanggilan model di jalur ini. Token dan biaya respons model tidak diukur. Kueri historis memakai ukuran indeks terakhir S007.

## Variasi pada 10.000 file

| Putaran | Tanggal lokal | Baca awal (s) | Update kosong (s) | Satu lokal (s) |
|---|---|---:|---:|---:|
| 1 | 2026-12-19 | 62,738 | 46,395 | 47,623 |
| 2 | 2026-12-19 | 43,550 | 38,408 | 46,059 |
| 3 | 2026-12-19 | 70,423 | 68,773 | 49,166 |
| 4 | 2026-12-20 | 55,957 | 81,220 | 81,592 |
| 5 | 2026-12-20 | 51,068 | 34,061 | 33,852 |

Proses Windows terputus di tengah percobaan keempat. Tidak ada laporan parsial yang dipakai. Tiga putaran pertama selesai pada 19 Desember. Putaran keempat dimulai lagi dari fixture dan indeks baru pada 20 Desember, dilanjutkan putaran kelima. Versi runtime, dependensi parser, hash kode dan alat ukur sama saat dilanjutkan. Mesin juga digunakan untuk kegiatan lain. Durasi di sini mencerminkan kondisi lokal selama dua sesi dengan cache OS yang tidak dikendalikan.

## Pertumbuhan pada 100 update kosong

[Riwayat S001–S101](shared-growth-1.json) memakai 100 file yang sama dan satu indeks terpisah. Seluruh 100 update memakai ulang hasil parsing. Hash manifest, konfigurasi dan graph tetap sama. Tabel objek tetap berisi tiga payload dengan satu graph unik.

| Update selesai | Snapshot aktif | Metadata (byte) | Indeks SQLite (byte) |
|---:|---|---:|---:|
| 0 | S001 | 1.134 | 913.408 |
| 25 | S026 | 33.166 | 958.464 |
| 50 | S051 | 65.192 | 995.328 |
| 75 | S076 | 97.218 | 1.032.192 |
| 100 | S101 | 129.248 | 1.077.248 |

Metadata snapshot dan run bertambah **128.114 byte** atau rata-rata 1.281,14 byte per update. File indeks bertambah **163.840 byte (160 KiB)**, termasuk alokasi halaman dan struktur SQLite. Median durasi 1,132 detik dengan rentang 0,677–2,668 detik. Hasil ini hanya berlaku untuk deret tanpa perubahan pada 100 file. Ukuran graph baru setelah perubahan nyata bisa jauh lebih besar.

## Diagnosis dan keputusan optimasi

[Replay terpisah](stages.json) mengukur bagian dalam `main` melalui [diagnose.py](../P7.2/diagnose.py) pada fixture baru 10.000 file. Urutannya baca awal, update kosong, lalu satu file lokal. Setiap tahap mengecualikan waktu fungsi lain yang diukur di dalamnya. Pengukuran instrumentasi ini tidak masuk median lima putaran.

| Tahap (detik) | Baca awal | Update kosong | Satu lokal |
|---|---:|---:|---:|
| Buka, verifikasi handle dan baca file | 12,567 | 12,264 | 12,419 |
| Identitas dan batas path | 7,264 | 7,031 | 7,218 |
| Sisa inventarisasi termasuk hashing | 5,616 | 5,394 | 5,557 |
| Inspeksi sintaks dan pemakaian cache | 5,964 | 1,341 | 1,490 |
| Resolusi graph | 1,471 | 1,416 | 1,652 |
| Perbandingan | 0,000 | 0,347 | 0,921 |
| Muat versi | 0,233 | 1,135 | 1,255 |
| Persiapan cache | 0,000 | 0,558 | 0,465 |
| Penulisan cache | 0,200 | 0,236 | 0,320 |
| Validasi graph | 0,525 | 1,166 | 1,066 |
| Publikasi | 1,515 | 1,264 | 1,104 |
| Lainnya | 1,175 | 1,364 | 1,543 |
| Total main | 36,532 | 33,516 | 35,010 |

[Dua pemindaian](../../../skills/read-codebase/scripts/baseline.py) menjalankan [pembacaan file](../../../skills/read-codebase/scripts/inventory.py) sebanyak 20.000 kali untuk 10.000 modul. Gabungan tiga baris pertama menyerap 73,7% waktu update kosong dan 72,0% waktu satu file lokal. Pada perubahan satu file, inspeksi sintaks masih dipanggil 10.000 kali dengan satu parsing baru. Menghilangkan seluruh biaya inspeksi sintaks saja hanya menghemat sekitar 1,49 detik dalam replay ini.

**Keputusan P7.3** adalah mempertahankan target di bawah 50% dan memprioritaskan optimasi inventarisasi. Uji prototipe yang memakai ulang hasil identifikasi direktori dalam satu pemindaian dan mengurangi pekerjaan per file yang berulang. Bandingkan secara terpisah dengan biaya memuat objek SQLite dan cache saat update. Tetap periksa identitas file terbuka, batas direktori, perubahan isi saat pemindaian, dan konsistensi sebelum publikasi. Tolak perubahan yang melemahkan pemeriksaan ini. Ukur ulang kelima putaran pada varian yang dioptimalkan sebelum menyimpulkan ada percepatan.

Pertumbuhan riwayat dengan perubahan nyata juga layak diperiksa. Pada 10.000 file, indeks dari S003 ke S004 naik sekitar 44,11 MiB untuk satu perubahan lokal. Deduplikasi graph identik membantu update kosong. Uji penyimpanan per bagian graph bila biaya kapasitas ini menjadi kendala.

## Prosedur dan verifikasi

- [Protokol bagian 8–9](../../fixtures.md) menjelaskan mutasi kumulatif yang terpisah, cache dan perintah. [Lingkungan](environment.json) mencatat versi beserta hash. [Runner](../../../tests/benchmark_repeat.py) dan [pengukur proses](../../../tests/benchmark_process.py) memakai CLI asli. Pengukuran mencakup proses baru, pembungkus penghitung dan stdout. Pembuatan fixture, audit input eksternal serta kontrol akurasi berlangsung di luar durasi.
- Setiap putaran mencakup S001–S007, diff S001 ke S006 dan pembukaan S001. Seluruh update kosong dan pembacaan ulang cocok dengan S001 masing-masing. Untuk S004–S007, **60 dari 60** kontrol full read pada indeks terpisah cocok pada hash manifest, konfigurasi dan graph. Seluruh 105 snapshot juga cocok dengan acuan P7.2. Selisih fakta deterministik terdeteksi nol. Kesetaraan ini menguji konsistensi. Kelengkapan hubungan terhadap kode nyata perlu acuan terpisah.
- Pemeriksaan nama, isi dan waktu modifikasi file setelah setiap operasi CLI mendeteksi nol perubahan masukan oleh CLI. Hanya generator dan mutasi yang direncanakan mengubah fixture sintetis. Perubahan satu modul bersama di 10.000 file menjangkau 8.550 modul lain. Penambahan konfigurasi memicu parsing ulang penuh. Diff historis melaporkan 102 file berubah. Kedua kueri mempertahankan S007 sebagai versi aktif.
- [Pemeriksa](check_results.py) memvalidasi bukti tersimpan tanpa memindai ulang fixture. Perintah pertama di bawah menghitung ulang agregat di memori dan membandingkannya dengan laporan. Perintah kedua menjalankan regresi secara berurutan.

```powershell
.venv\Scripts\python.exe -I -B docs/verification/P7.3/check_results.py
.venv\Scripts\python.exe -I -B -m unittest discover -s tests
```

[Empat tes pengukuran](../../../tests/test_benchmark_repeat.py) mencakup statistik, kelengkapan putaran, pemeriksaan data yang sengaja diubah dan pertumbuhan riwayat. Tes awal gagal karena modul belum tersedia, kemudian seluruhnya lulus. Regresi 27 modul dengan tiga proses paralel selesai dalam 150,16 detik. Total 272 tes, 271 lulus, 0 gagal dan 1 dilewati. Windows tidak memberi hak membuat symlink untuk `test_file_symlink`. Validasi Skill Creator lulus.

Tidak ada perubahan pada kode runtime skill. Penilaian Jev tidak tersedia karena kredensial OpenRouter tidak ditemukan dan tidak digunakan model pengganti. P7.4 mencakup pengujian privasi dan keandalan pada input sintetis.
