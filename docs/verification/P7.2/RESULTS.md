# P7.2 · Biaya pembacaan dan riwayat snapshot

19 Desember 2026 · Satu putaran per ukuran · TypeScript `shared` · seed 71 · profil `structural`

Pada 10.000 file, perubahan satu file lokal memerlukan **81,1% waktu baca awal** walaupun hanya satu file diparse ulang. Update kosong memakai ulang seluruh hasil parsing dan membutuhkan **49,39 detik**. Angka ini memberi alasan untuk memeriksa pekerjaan yang masih dilakukan pada semua file. Target median di bawah 50% tetap terbuka sampai P7.3.

## Waktu CLI dalam detik

| Operasi | [100 file](shared-100.json) | [1.000 file](shared-1000.json) | [10.000 file](shared-10000.json) |
|---|---:|---:|---:|
| Baca awal, indeks kosong | 0,782 | 5,929 | 49,532 |
| Baca ulang penuh | 0,734 | 4,183 | 47,049 |
| Update kosong | 0,899 | 5,067 | 49,392 |
| Satu file lokal | 0,898 | 4,655 | 40,168 |
| 1% file lokal | 0,775 | 4,665 | 39,495 |
| Satu modul bersama | 0,701 | 5,518 | 44,381 |
| Konfigurasi global | 0,954 | 5,681 | 46,360 |
| Diff S001 → S006 | 0,288 | 0,539 | 5,260 |
| Buka S001 dari S007 | 0,259 | 0,310 | 2,029 |

[Protokol dan mutasi](../../fixtures.md#8-pengukuran-satu-putaran--p72) menjelaskan satu riwayat berurutan per ukuran. [Runner](../../../tests/benchmark_runner.py) menjalankan proses CLI baru untuk tiap operasi. `wall_ms` memakai `perf_counter_ns` dari sebelum proses dimulai sampai stdout Markdown selesai ditangkap. `core_ms` adalah metrik internal dari [baseline](../../../skills/read-codebase/scripts/baseline.py) sampai perbandingan selesai. Metrik ini mengecualikan startup, penulisan cache, publikasi snapshot dan pencetakan hasil.

## Akurasi dan biaya penyimpanan

| Pemeriksaan | 100 file | 1.000 file | 10.000 file |
|---|---:|---:|---:|
| File diparse ulang saat update kosong | 0 | 0 | 0 |
| File diparse ulang saat perubahan 1% | 1 | 10 | 100 |
| Pemakai langsung modul bersama | 72 | 720 | 7.200 |
| Modul lain yang berpotensi terdampak, termasuk transitif | 85 | 855 | 8.550 |
| File diparse ulang saat konfigurasi berubah | 100 | 1.000 | 10.000 |
| File berubah pada diff S001 → S006 | 3 | 12 | 102 |
| Ukuran SQLite S001 dalam MiB | 0,87 | 8,21 | 81,60 |
| Ukuran SQLite S002 dalam MiB | 0,87 | 8,21 | 81,60 |
| Ukuran SQLite S003 dalam MiB | 0,87 | 8,21 | 81,60 |
| Ukuran SQLite S007 dalam MiB | 2,67 | 25,88 | 258,05 |

- Perubahan satu file lokal maupun modul bersama hanya memicu satu parsing baru. Perubahan lokal dan 1% tidak memiliki pemakai lain. Dampak modul bersama dihitung ulang dari resep dependensi P7.1. Angka ini menunjukkan jangkauan potensial, tanpa menyimpulkan bahwa perilaku seluruh pemakai berubah.
- Cache berlaku pada S003–S006. Pada S007, penambahan `tsconfig.json` menghasilkan `GLOBAL_CHANGE` dan analisis ulang penuh atas semua modul TypeScript.
- Untuk setiap ukuran, S002 dan S003 memiliki hash manifest, konfigurasi dan graph yang sama dengan S001. Tabel `objects` tetap berisi tiga objek dengan satu graph unik. Ukuran file indeks juga mencakup metadata dan alokasi halaman SQLite. Pertumbuhan jangka panjang perlu diuji dengan 100 update kosong.
- Hash manifest, konfigurasi dan graph S004–S007 cocok dengan 12 pembacaan penuh independen pada indeks kosong. Pemeriksaan dijalankan setelah pengukuran di masing-masing ukuran. Jumlah, nama, SHA-256 dan waktu modifikasi file masukan diperiksa setelah tiap proses CLI. Tidak terdeteksi perubahan oleh CLI. Audit ini tidak mendeteksi tulisan sementara yang dipulihkan persis sebelum proses selesai.
- Diff melintasi lima transisi sebelum profil berubah. `show S001` mengembalikan identitas graph awal. Kedua kueri mempertahankan S007 sebagai versi aktif. Waktu buka versi lama hanya mencakup pembacaan historis, tanpa menulis kembali source atau mengganti versi aktif.

## Diagnosis terpisah pada 1.000 file

[Replay](diagnose.py) memakai urutan baca awal → update kosong → satu file lokal pada fixture baru. Tiap proses mengukur waktu di dalam `main` dengan pembungkus sementara untuk fungsi terpilih. Waktu panggilan bersarang dikeluarkan dari tahap induk. [Data diagnostik](stages.json) mencatat hitungan panggilan dan milidetik sebelum pembulatan tabel. Biaya pelacakan masuk ke replay. Angka ini tidak digabungkan dengan durasi CLI di atas.

| Tahap dalam ms | Baca awal | Update kosong | Satu file lokal |
|---|---:|---:|---:|
| Dua inventarisasi, di luar inspect | 2.590,8 | 2.519,7 | 2.766,9 |
| Inspeksi sintaks, termasuk pemakaian cache | 641,4 | 112,3 | 131,7 |
| Persiapan update | 0,0 | 56,1 | 58,8 |
| Resolusi graph | 114,6 | 184,4 | 157,4 |
| Perbandingan | 0,0 | 50,4 | 72,7 |
| Pembacaan versi | 23,5 | 113,6 | 115,3 |
| Validasi graph | 38,2 | 105,0 | 77,4 |
| Penyimpanan cache sintaks | 30,5 | 36,2 | 42,4 |
| Publikasi snapshot | 156,0 | 105,9 | 120,2 |
| Sisa waktu main | 154,1 | 179,8 | 156,1 |
| Total main | 3.749,1 | 3.463,4 | 3.698,9 |

Dua panggilan `capture` menyerap **72,8%** durasi `main` pada update kosong dan **74,8%** pada satu file lokal, setelah waktu inspeksi sintaks dipisahkan. [Mesin pembacaan](../../../skills/read-codebase/scripts/baseline.py) menginventarisasi input, lalu memeriksa kembali konsistensinya sambil memproses sintaks. `inspect` tetap dipanggil 1.000 kali walaupun jumlah parsing baru hanya 0 atau 1. Angka inventarisasi mencakup penelusuran file dan hashing. Pengukuran ini belum memisahkan biaya disk, pemeriksaan path dan hashing.

Prioritas P7.3 adalah menguji ulang kontribusi inventarisasi pada 10.000 file. Pertahankan deteksi perubahan input di tengah pemindaian saat menilai opsi percepatan. Jangan mengekstrapolasi persentase diagnosis 1.000 file ke ukuran lain.

## Lingkungan dan reproduksi

[Data mesin](environment.json) mencatat Windows 11 Pro build 26300, i5-8365U 4 core / 8 thread, RAM terlihat 15,82 GiB dengan sekitar 1,95 GiB tersedia saat pengecekan awal, SSD PC SN520 NVMe WDC 512 GB dan NTFS. Python 3.12.10 64-bit, SQLite 3.49.1, tree-sitter 0.27.0, tree-sitter-typescript 0.23.2. ID internal `read-codebase-p3.5` dilengkapi hash versi kode. `scripts_sha256` menghitung SHA-256 dari gabungan nama file ASCII, byte nol dan digest biner SHA-256 setiap file `scripts/*.py` dalam urutan nama.

Seluruh input dibuat lokal tanpa Git. Baca awal memakai indeks kosong dan cache sintaks kosong. Pembuatan serta verifikasi input sudah membaca file sebelum pengukuran. Cache sistem operasi tidak dikosongkan. Urutan tetap, ukuran modul yang kecil, kondisi mesin dan satu sampel per kasus membatasi generalisasi ke repositori nyata.

Jalankan dari root pengembangan dengan parser yang sama. Perintah pertama memeriksa bukti tersimpan tanpa pemindaian ulang. Perintah lain menghasilkan pengukuran baru ke stdout atau menjalankan tes. Jalankan masing-masing secara terpisah agar tes tidak bersaing dengan pengukuran.

```powershell
.venv\Scripts\python.exe -I -B docs/verification/P7.2/check_results.py
foreach ($size in 100,1000,10000) {
    .venv\Scripts\python.exe -I -B tests/benchmark_runner.py --size $size
    if ($LASTEXITCODE -ne 0) { throw "Benchmark gagal" }
}
.venv\Scripts\python.exe -I -B docs/verification/P7.2/diagnose.py
.venv\Scripts\python.exe -I -B -m unittest discover -s tests -p test_benchmark_runner.py -v
.venv\Scripts\python.exe -I -B -m unittest discover -s tests
```

## Pengujian dan batas tahap

- [Pemeriksa laporan](check_results.py) memvalidasi 27 pengukuran, resep input, urutan snapshot, statistik cache, jangkauan dependensi, deduplikasi, kesetaraan hash, kueri historis, lingkungan dan penjumlahan waktu diagnosis.
- [Tes runner](../../../tests/test_benchmark_runner.py) awalnya gagal karena modul belum ada. Ketiga tes lulus setelah implementasi. Regresi 26 modul dengan tiga proses paralel selesai dalam 231,34 detik. Dari 268 tes, 267 lulus, 0 gagal dan 1 dilewati. Windows tidak memberi hak membuat symlink untuk `test_file_symlink`. Regresi dimulai setelah pengukuran utama, bersamaan dengan kontrol akurasi terakhir. Perintah discovery penuh di atas adalah padanan berurutan.
- Validasi Skill Creator dan verifikasi hash 39 skrip runtime, generator dan runner lulus. Tidak ada perubahan runtime skill. Kredensial OpenRouter tidak tersedia sehingga tidak ada penilaian Jev atau model pengganti.
- P7.3 mengukur median dan rentang minimal lima putaran, RAM puncak, byte dibaca, parsing ulang, ukuran indeks, konteks AI, selisih fakta dan pertumbuhan metadata 100 update kosong. Belum ada klaim performa lintas mesin, bahasa atau host.
