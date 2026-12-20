# P9.5 · Tinjauan kandidat rilis

20 Desember 2026 · **Ringkasan selesai. Kandidat lokal, belum dipublikasikan.**

[Catatan kandidat](../../../RELEASE-CANDIDATE.md) · [Changelog](../../../CHANGELOG.md) · [Manifest enam ZIP](../P9.3/manifest.json) · [Bukti pemeriksaan paket](packages.txt)

## Keputusan

CLI dan paket dapat dievaluasi secara lokal dari salinan tepercaya. Dukungan penuh enam klien belum terverifikasi. Nomor versi publik, alamat repositori, commit dan tag belum ditetapkan. Identitas kandidat saat ini memakai nama arsip beserta SHA-256 dari manifest P9.3. Tidak ada perubahan pada core, skema v1, adapter, isi ZIP atau [lisensi MIT](../../../LICENSE) milik [@BattleCodex](https://github.com/BattleCodex).

## Verifikasi P9.5

Windows 11 AMD64, Python 3.12.10, SQLite 3.49.1, tree-sitter 0.27.0 dan tree-sitter-typescript 0.23.2. Pengujian memakai proyek toko dan tiket sintetis serta profil sementara. Pengujian tidak memerlukan akun AI.

| Pemeriksaan | Hasil |
|---|---|
| [Audit ZIP](../P9.3/check_packages.py) dan [build bersih](../P9.4/check_clean.py) | Enam paket cocok dengan manifest, termasuk lisensi dan pemberitahuan pihak ketiga. Build dari 60 input tanpa ZIP awal, instalasi, 42 operasi adapter dan uninstall lulus dalam 25,44 detik. Tidak ada berkas tertinggal di profil uji |
| [Panduan dan demo toko](../P9.1/check_readme.py) | Lulus dalam 4,84 detik. Tanpa paket Python tambahan, S001 dan S002 menghasilkan laporan dan viewer. Pemasangan sementara Codex membaca riwayat yang sama. Pelepasan paket mempertahankan data |
| [Demo tiket](../../../examples/tickets.py) | Satu putaran lulus dalam 4,86 detik. Rantai tiga snapshot, hash, tiga diff, diagram, viewer dan alur Board cocok dengan acuan. Tidak membuktikan pengiriman event |
| [Kontrol publikasi](../P9.4/test_source.py) | Tiga tes lulus dalam 0,032 detik. Mencakup penolakan nilai sensitif buatan, perubahan daftar dan perubahan data riset |
| [Inventaris](../P9.4/source-files.txt) dan ekspor sementara | 342 entri utama termasuk tiga berkas baru P9.5, ditambah tiga JSON [riset sintetis](../../../research/interop/P2.4/exports.sha256). Total 345 berkas, terdiri dari 330 teks dan 15 screenshot. Indeks serta isi ekspor Git sementara diperiksa tanpa commit. Root pengembangan tetap tanpa Git |

P9.5 menambahkan catatan kandidat, halaman ini dan log paket. [Pemeriksaan P9.4](../P9.4/RESULTS.md) tetap menjadi acuan regresi penuh dan Linux. P9.5 mengulang pengujian terarah di Windows. Tidak ada pengulangan pengujian klien asli atau benchmark 10.000 file. Jev melalui OpenRouter dan Claude-Mem tidak tersedia pada sesi ini.

## Mengulang pemeriksaan

Dari root proyek, gunakan Python 3.12 dengan [parser terkunci](../../../skills/read-codebase/scripts/requirements-structural.txt). Audit pertama atas ZIP memerlukan folder `dist` yang sesuai checkout. Untuk salinan baru, buat folder itu dengan `python -I -B adapters/build_packages.py` hanya jika belum ada. Pengujian build bersih menyiapkan paket sendiri.

```powershell
.venv/Scripts/python.exe -I -B docs/verification/P9.3/check_packages.py
.venv/Scripts/python.exe -I -B docs/verification/P9.4/check_clean.py
.venv/Scripts/python.exe -I -B docs/verification/P9.1/check_readme.py
.venv/Scripts/python.exe -I -B examples/tickets.py --check
.venv/Scripts/python.exe -I -B docs/verification/P9.4/test_source.py -v
.venv/Scripts/python.exe -I -B docs/verification/P9.4/check_source.py --rehearse
```

## Sebelum publikasi

1. Lanjutkan [P8.3](../P8.3/RESULTS.md) untuk menutup celah di klien asli. Catat pemicu, eksekusi, riwayat lintas sesi dan fallback Markdown per klien. Hasil helper terpisah dari penilaian kualitas jawaban model.
2. Sesuai arahan pemilik, tunggu repo siap untuk macOS. Jalankan [workflow manual](../../../.github/workflows/core-portability.yml) pada checkout Git yang sebenarnya dan catat hasil tiga runner di [P8.4](../P8.4/RESULTS.md). Periksa `check_source.py --tracked` terhadap file yang akan dirilis. Pemeriksaan pola perlu dilengkapi tinjauan perubahan manual.
3. Tinjau ulang [batas performa](../P7.3/RESULTS.md), [privasi](../P7.4/RESULTS.md), [atribusi](../../dependencies.md) dan [rollback](../../versioning.md) jika kandidat berubah. Perbarui status dukungan dan checksum sesuai artefak akhir.
4. Tentukan repositori tujuan, versi dan izin bersama pemilik sebelum push, tag atau publikasi. Jangan menyertakan indeks, laporan atau data privat.
