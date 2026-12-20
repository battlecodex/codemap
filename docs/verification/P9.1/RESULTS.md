# P9.1 · Dokumentasi publik dan quickstart

20 Desember 2026 · **DONE** untuk dokumentasi · Rilis belum dipublikasikan.

[README](../../../README.md) · [Panduan Indonesia](../../quickstart.md) · [Contoh](../../../examples/quickstart.py) · [Viewer contoh](quickstart.html) · [Template laporan bug](../../../.github/ISSUE_TEMPLATE/bug_report.md)

## Ruang lingkup

Kredit proyek mengarah ke [@BattleCodex](https://github.com/BattleCodex). README menjelaskan versi Python, perbedaan inventaris dan graph, pemanggilan per host, batas analisis statis, data privat, pemulihan, penghapusan satu riwayat proyek, serta masalah umum. Saat P9.1, lisensi dan alamat repositori resmi belum ditentukan. Pemilik kemudian menetapkan [MIT](../../../LICENSE) pada P9.3. [Usulan pengembangan](../../feature-roadmap.md) terpisah dari fitur yang sudah tersedia.

## Hasil pada salinan bersih

[Pemeriksa](check_readme.py) menyalin berkas yang diperlukan ke direktori sementara, mencocokkan argumen tetap dengan perintah di README dan menjalankannya tanpa site packages. Proyek sintetis memakai path berspasi dan Unicode. Seluruh tindakan instalasi menggunakan profil sementara.

| Lingkungan | Hasil aktual |
|---|---|
| [Windows 11, Python 3.12.10](windows.txt) | Lulus dalam 7,927 detik |
| [Linux x86_64, Python 3.12.15](linux.txt) | Lulus dalam 15,295 detik termasuk persiapan container tanpa jaringan |

- Demo menghasilkan S001 dan S002, dua laporan dan HTML perbandingan dengan relasi panggilan yang baru. [Salinan HTML](quickstart.html) dihasilkan dari contoh dan diperiksa isinya. Interaksi browser belum diuji ulang pada fase ini.
- Pada fixture terpisah, `quick` tidak membuat penyimpanan. Pembacaan struktural, update, history, diff, status dan `--recover` lulus. Indeks tetap memiliki dua versi dalam satu riwayat dengan S002 sebagai versi aktif. Isi dan waktu modifikasi sumber tidak berubah akibat helper.
- Preview installer tidak menulis ke profil. Adapter Codex hasil pemasangan dapat membaca riwayat versi CLI. Setelah uninstall, history tetap sama. Pemeriksaan ini tidak menguji aplikasi Codex.
- Empat permintaan sesi lanjutan pada panduan Indonesia lulus pada demo toko, termasuk pencarian satu pemanggil `discount`. Pemasangan dependensi melalui internet tidak menjadi bagian uji quickstart.
- [Validasi paket](packages.txt) memeriksa sumber dan enam ZIP baru, pemasangan gabungan, uninstall serta pemeriksaan core P8.4 pada Windows. [Manifest P9.1](manifest.json) menggantikan acuan build aktif setelah revisi panduan. Build P8.1 dan P9.1 kini historis. Lihat [manifest P9.3](../P9.3/manifest.json) untuk ZIP terbaru.
- Empat tes paket, 16 tes pemulihan dan 11 kontrol interoperabilitas lulus. [Acuan P2](../../../research/interop/P2.4/check_core.py) mempertahankan 10 simpul, 11 relasi dan pemeriksaan lokasi panggilan. Hasil ini tidak menggantikan regresi rilis P9.4.

## Temuan

Pemeriksa awal mengharapkan penanda status yang sama pada setiap hasil Markdown. Operasi dengan `--save-reports` menampilkan judul INDEX, sedangkan operasi lain pada contoh menampilkan status. Pemeriksa sekarang membedakan kedua keluaran.

Setelah pemisahan riset, tes lama membandingkan keseluruhan graph P2 dengan format terkini. Empat koleksi lapisan dan satu bukti komponen dari P5 menyebabkan perbedaan. Pemeriksa kini menambahkan ekspektasi spesifik untuk data tersebut sebelum membandingkan seluruh objek. Data historis dan implementasi core tidak diubah. Metadata produsen, asal dependensi, lisensi dan fixture pembanding dipertahankan di [arsip riset](../../../research/interop/P2.4), terpisah dari dokumentasi produk dan paket skill.

## Reproduksi

Jalankan dari root checkout dengan Python 3.12. Pemeriksa README dapat berjalan tanpa parser pihak ketiga. Untuk acuan P2 gunakan interpreter yang memiliki [parser terkunci](../../../skills/read-codebase/scripts/requirements-structural.txt).

```sh
python -I -B docs/verification/P9.1/check_readme.py
python -I -B research/interop/P2.4/test_probe.py
python -I -B research/interop/P2.4/check_core.py
python -I -B -m unittest discover -s tests -p test_packages.py
python -I -B -m unittest discover -s tests -p test_recovery.py
```

Lihat [uji klien](../P8.3/RESULTS.md) dan [uji OS](../P8.4/RESULTS.md) untuk pekerjaan terbuka. Pengguna menunda macOS sampai repo siap. Jev belum tersedia karena kunci OpenRouter tidak terdeteksi. Tidak ada penilaian dari model pengganti.
