# P9.4 · Regresi dan pemeriksaan sebelum publikasi

20 Desember 2026 · **Lulus lokal** · GitHub Actions dan macOS masih pending. Tidak ada push, tag atau publikasi.

[Roadmap](../../../ROADMAP.md) · [Daftar sumber](source-files.txt) · [Manifest paket](../P9.3/manifest.json) · [Workflow](../../../.github/workflows/core-portability.yml)

## Hasil

| Lingkungan | Regresi 31 modul | Enam paket dari direktori kosong |
|---|---|---|
| Windows 11 x64, Python 3.12.10, SQLite 3.49.1 | [296 lulus, 1 dilewati](windows.txt) · 424,28 detik | [42 operasi lulus](clean-windows.txt) · 129,81 detik |
| Linux x86_64, Python 3.12.15, SQLite 3.46.1 dalam Docker | [294 lulus, 3 dilewati](linux.txt) · 579,08 detik | [42 operasi lulus](clean-linux.txt) · 186,20 detik |

Kedua OS menjalankan [pembanding core](../P8.4/check_core.py) terhadap snapshot tiket A, B, C, update kosong dan analisis deep. Sidik jari keduanya sama dengan [acuan P8.4](../P8.4/platforms.json). Windows melewati symlink file karena keterbatasan izin. Linux menjalankannya. Dua tes Git dilewati di image Linux tanpa Git dan satu penghitung proses khusus Windows dilewati di Linux. Ketiganya lulus di Windows. Waktu mencakup beban beberapa proses bersamaan dan tidak dipakai sebagai benchmark performa.

[Runner regresi](regression.py) menjalankan discovery per modul `test_*.py` menggunakan tiga proses pekerja. Setiap modul memerlukan hasil unittest yang valid dan setidaknya satu tes. Ringkasan menyimpan nama modul, jumlah tes, durasi dan nama tes yang dilewati. Jika gagal, ulangi modul terkait dengan `python -I -B -m unittest discover -s tests -p test_packages.py -v` dan sesuaikan nama modul. Simpan log mentah secara lokal.

### Paket bersih

[Pemeriksa paket](check_clean.py) menyalin 60 input eksplisit, termasuk LICENSE dan THIRD_PARTY_NOTICES.txt. Ia membangun ZIP tanpa memakai `dist` yang ada, menjalankan audit P9.3, menguji instalasi enam paket dalam satu profil sintetis dan memeriksa bahwa uninstall menyisakan nol file. Manifest hasil build pada kedua OS cocok dengan P9.3 hingga SHA-256 tiap ZIP. Versi kompresor atau akhir baris berbeda bisa menghasilkan byte berbeda pada mesin lain. Pemeriksaan build ulang selalu memakai checkout dan lingkungan yang sama.

[Matriks](../P8.3/matrix.py) memeriksa read, update, history, diff, flow dan arsitektur Markdown. Ada enam operasi per host ditambah enam operasi bersama, termasuk perpindahan S001 ke S002 antaradapter. Semua operasi memakai helper lokal, proyek sintetis dan data eksternal sementara. Klien AI tidak dijalankan. Windows juga lulus ulang untuk quickstart P9.1, demo tiket P9.2, pemulihan P9.3 dan perbandingan graph acuan P2.3.

## Daftar sumber

Angka di bawah merekam pemeriksaan P9.4. [Daftar utama](source-files.txt) mengikuti kandidat terbaru. Lihat [P9.5](../P9.5/RESULTS.md) untuk perubahan setelah tahap ini.

- **342 file** terdiri dari 339 entri di [daftar utama](source-files.txt) dan tiga JSON eksperimen sintetis dalam [daftar riset](../../../research/interop/P2.4/exports.sha256). Hash riset memakai LF. Asal produsen tetap ada pada data eksperimen. Tidak ada implementasi atau wheel riset di ZIP. Lihat [audit dependensi](../../dependencies.md).
- [Pemeriksa sumber](check_source.py) membandingkan inventaris dengan daftar yang ditinjau. Ia mengabaikan penyimpanan privat lokal, lingkungan virtual, keluaran build, direktori uji dan metadata Git di root. Link, hardlink, file khusus, tipe tak dikenal serta entri baru atau hilang ditolak. Opsi `--tracked` juga membandingkan semua nama file pada indeks Git sehingga file yang telanjur dilacak tidak lolos hanya karena masuk ignore.
- **327 file teks** diperiksa terhadap pola jalur lokal, URL berkredensial, kunci privat, token dan penetapan kredensial. Temuan awal ditelusuri ke path contoh, pola escape dan penanda tes sintetis. Pengecualian dibatasi ke literal yang diketahui pada file yang ditinjau. Contoh di luar lokasi yang ditentukan dan token dengan akhiran tambahan diuji secara negatif. Tidak ditemukan kecocokan privat yang belum terjelaskan. Pemindaian berbasis pola tidak mendeteksi semua jenis rahasia.
- **15 screenshot** P4.2–P4.4 dan P9.2 ditinjau secara visual pada lembar pratinjau. Struktur PNG hanya memuat IHDR, IDAT dan IEND. [Hash gambar](screenshots.sha256) mengunci byte yang diperiksa. Setiap perubahan gambar perlu ditinjau lagi. Hasil privat P7.5 tidak disertakan.
- Tiga [tes pemeriksa](test_source.py) meliputi penanda buatan, pembatasan pengecualian, perubahan data riset, file tambahan dan simulasi file terlarang yang sudah dilacak. Latihan Git 2.54.0 di Windows memakai folder baru, konfigurasi terisolasi, indeks sementara dan ekspor ulang. Tidak membuat commit atau mengubah repo pemilik. Semua lokasi dan isi ekspor diperiksa kembali dengan normalisasi LF untuk teks.

## Mengulang

Dari checkout lengkap dengan Python 3.12 dan [parser terkunci](../../../skills/read-codebase/scripts/requirements-structural.txt), jalankan perintah berikut. Opsi `--rehearse` memerlukan Git. Tanpa opsi, pemeriksa hanya membaca kandidat lokal.

```sh
python -I -B docs/verification/P9.4/test_source.py -v
python -I -B docs/verification/P9.4/check_source.py --rehearse
python -I -B docs/verification/P8.4/check_core.py
python -I -B docs/verification/P9.4/regression.py
python -I -B docs/verification/P9.4/check_clean.py
```

Regresi Windows dijalankan dari salinan input tes dengan interpreter proyek. Linux memakai dua container sementara tanpa jaringan dengan mount input read-only, image lokal `python:3.12-slim` dan wheel lokal. [Runner Linux](../P8.4/run_linux.ps1) menyediakan `-ReleaseChecks` untuk mengulang pembanding, regresi dan paket secara berurutan di satu container. Prasyarat wheel ada di [P8.4](../P8.4/RESULTS.md). Pemeriksaan inventaris memerlukan checkout lengkap.

### Sebelum rilis

1. Jika ada penambahan file, tinjau asal, isi dan path terlebih dahulu. Ubah daftar terkait secara eksplisit dan ulangi pemeriksaan. Jangan menambahkan hasil scan proyek, cache atau log mentah.
2. Ketika checkout Git sudah tersedia, periksa perubahan staged dan jalankan `python -I -B docs/verification/P9.4/check_source.py --tracked` dari checkout bersih yang akan dirilis. Pemeriksaan indeks membandingkan nama. Pemeriksaan isi membaca working tree.
3. [Workflow manual](../../../.github/workflows/core-portability.yml) memakai langkah pemeriksaan yang sama untuk tiga runner. Struktur YAML, izin baca, pilihan runner dan referensi skrip diperiksa lokal. Folder pengembangan belum merupakan checkout Git. [Pemicu manual GitHub](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow) memerlukan workflow di branch default. Eksekusi hosted, P8.3 dan macOS tetap terbuka. Tidak ada akses Jev melalui OpenRouter atau Claude-Mem pada sesi ini.
