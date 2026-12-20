# P9.3 · Audit distribusi dan kompatibilitas

20 Desember 2026 · **DONE** · Belum dipublikasikan.

[Changelog](../../../CHANGELOG.md) · [Komponen dan sumber lisensi](../../dependencies.md) · [Pemberitahuan pihak ketiga](../../../THIRD_PARTY_NOTICES.txt) · [Versi dan rollback](../../versioning.md) · [Manifest lokal](manifest.json)

## Ruang lingkup keputusan

Pemilik memilih [MIT License](../../../LICENSE) dengan `Copyright (c) 2026 BattleCodex` untuk karya asli [@BattleCodex](https://github.com/BattleCodex). Pemberitahuan pihak ketiga tetap terpisah. [Builder](../../../adapters/build_packages.py) membaca kedua dokumen dari root. [Tes paket](../../../tests/test_packages.py) memastikan build berhenti sebelum membuat folder keluaran jika LICENSE hilang atau kosong.

## Hasil yang terukur

- [Windows](windows.txt) menggunakan Python 3.12.10, SQLite 3.49.1 dan parser yang dipatok. Validator Skill Creator memakai interpreter terpisah dengan PyYAML 6.0.3. Uji unit paket 5/5 (17,427 detik), installer 8/8 (69,381 detik) dan pemulihan 16/16 (11,477 detik). Quickstart salinan bersih lulus. Durasi terpisah untuk skrip pendamping tidak direkam.
- [Linux x86_64](linux.txt) menggunakan Python 3.12.15 dan SQLite 3.46.1 pada image lokal `python:3.12-slim` tanpa jaringan. Build, audit dan latihan rollback lulus pada salinan di tmpfs dengan wheel lokal. Setiap platform memeriksa ZIP terhadap build sendiri. [Manifest](manifest.json) merekam build Windows.
- [Pemeriksa paket](check_packages.py) memeriksa import langsung, pin, kedua teks lisensi terpasang setelah normalisasi LF, enam host, manifest, daftar file dan hasil build ulang. Dua lisensi juga cocok dengan teks di wheel Linux. Pemeriksaan awal menganggap import `read_codebase` di adapter sebagai library eksternal. Setelah menelusuri pemasangan `host_request.py` di samping modul CLI, pemeriksa mensyaratkan modul lokal itu. Pengujian negatif pada salinan menolak tambahan file di folder distribusi, checksum salah serta ZIP berubah dengan checksum ikut diubah.
- Setiap ZIP memuat `LICENSE` dan `THIRD_PARTY_NOTICES.txt` yang identik dengan root. Perbandingan dengan build P9.3 sebelum persetujuan MIT menunjukkan hanya `LICENSE` yang ditambahkan. Codex dan OpenCode masing-masing memuat 53 file, empat host lain masing-masing 52. Tidak ada interpreter, wheel, alat riset, paket npm atau database. Keenam helper terpasang menghasilkan graph identik pada tiga sumber sintetis. Uji gabungan menghapus setiap skill dari satu profil sementara dan menyisakan nol file. Klien AI asli tidak dijalankan.
- [Tes installer](../../../tests/test_install.py) memakai dua checkout fixture berbeda pada format yang sama. Setelah upgrade, pemasangan kembali paket terdahulu mempertahankan S002 dan seluruh file riwayat. Keduanya memakai implementasi store v1. Cakupan ini belum membuktikan downgrade lintas skema.
- [Latihan rollback](check_restore.py) membuat S001 dan S002 beserta laporan, ekspor dan viewer. Salinan uji mendapat S003. Salinan pemulihan dari cadangan menghasilkan status, riwayat, dua show dan diff identik dengan keadaan awal. S003 hanya ada di salinan uji. Kode sumber tetap pada revisi terbaru. Salinan lain dengan `identity.version=2` ditolak oleh status, history dan update dengan `INDEX_CORRUPT` tanpa perubahan byte. [Tes recovery](../../../tests/test_recovery.py) memeriksa header masa depan, header v1 lama, jurnal dan kerusakan.

## Ulangi dari root pengembangan

Gunakan lingkungan Python 3.12 yang sudah berisi [parser yang dipatok](../../../skills/read-codebase/scripts/requirements-structural.txt). Pilih direktori build baru. Untuk memeriksa build aktif, gunakan `--dist dist` dan lewati langkah build.

```powershell
.venv/Scripts/python.exe -I -B adapters/build_packages.py --output .p93-build-probe
.venv/Scripts/python.exe -I -B docs/verification/P9.3/check_packages.py --dist .p93-build-probe
.venv/Scripts/python.exe -I -B -S docs/verification/P9.3/check_restore.py
.venv/Scripts/python.exe -I -B -m unittest discover -s tests -p test_packages.py -v
.venv/Scripts/python.exe -I -B -m unittest discover -s tests -p test_install.py -v
.venv/Scripts/python.exe -I -B -m unittest discover -s tests -p test_recovery.py -v
.venv/Scripts/python.exe -I -B docs/verification/P9.1/check_readme.py
```

Untuk validasi tambahan, tetapkan `$validator` ke path lokal `quick_validate.py` dari Skill Creator. Pemeriksaan gabungan memakai `dist` di root dan membutuhkan build aktif yang cocok dengan checkout.

```powershell
python -B docs/verification/P8.1/check_packages.py --validator $validator --python .venv/Scripts/python.exe --dist .p93-build-probe
.venv/Scripts/python.exe -I -B docs/verification/P8.2/check_coexistence.py
```

## Batas

Audit memakai source, metadata, teks lisensi dan paket lokal. Riwayat eksperimen dan alat pengujian dipisahkan dari distribusi. Periksa kembali daftar source, asal materi pihak ketiga dan artefak aktual sebelum publikasi. Tidak ada akses Jev via OpenRouter atau Claude-Mem pada sesi ini. Verifikasi host P8.3, macOS, regresi P9.4 dan publikasi belum selesai.
