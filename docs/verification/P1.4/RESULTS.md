# P1.4 · Penutupan fase inventaris

18 Desember 2026 · [Kontrak CLI](../../contracts.md) · [Tes operasi](../../../tests/test_operations.py) · [Roadmap](../../../ROADMAP.md)

**P1.4 dan P1 selesai untuk CLI inventaris lokal.** Belum ada ekstraksi AST, graph dependensi, pemeriksaan runtime, pembaruan inkremental atau registrasi di host. Perintah lokal menerima sintaks host lewat --request.

## Demo yang disimpan

Buka [ringkasan Markdown](example/INDEX.md) atau [laporan JSON](example/report.json). Artefak ini dihasilkan CLI dari proyek tiket sintetis di folder sementara. Tidak ada data dari proyek contoh privat.

1. Fixture tanpa Git memuat Board.tsx, package.json, routes.py dan requirements.txt, ditambah input privat sintetis, aturan ignore dan contoh file terabaikan. Status awal empty. Quick tidak membuat indeks.
2. Read pertama membuat S001. Penambahan service/policy.py dan perubahan service/routes.py diikuti read kedua dengan --save-reports.
3. S002 memiliki induk S001. Laporan mencatat satu file baru, satu berubah, nol dihapus, lima file terinventarisasi dan tiga dilewati. Direktori dependency dipangkas. Marker privat, nama file privat yang diuji dan path absolut sementara tidak muncul dalam kedua laporan.
4. JSON yang disimpan sama dengan hasil stdout. Status membaca S002 sebagai versi aktif. Hanya laporan yang dibawa ke folder ini. Database dan sumber fixture sementara tidak disertakan.

## Reproduksi pengujian

```powershell
python -B tests/test_operations.py -v
python -B -m unittest discover -s tests -v
python -B docs/verification/P0.2/check_examples.py
python -B docs/verification/P0.4/check_acceptance.py
```

Uji Linux dari PowerShell memakai image Python lokal, tanpa jaringan. Folder skill dan tes dipasang hanya baca, sedangkan fixture serta penyimpanan uji berada di tmpfs.

```powershell
docker run --rm --pull=never --network none --read-only --cap-drop ALL --security-opt no-new-privileges --user 65534:65534 --tmpfs /tmp:rw,noexec,nosuid,size=96m --mount "type=bind,source=$PWD\skills,target=/src/skills,readonly" --mount "type=bind,source=$PWD\tests,target=/src/tests,readonly" python:3.12-slim python -I -B -c "import shutil,os,unittest,sys;print(sys.version);shutil.copytree('/src','/tmp/test');os.chdir('/tmp/test');suite=unittest.defaultTestLoader.discover('tests');sys.exit(not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful())"
```

| Lingkungan | Hasil |
|---|---|
| Windows AMD64, Python 3.12.10 | 53 lulus dari 54 dalam 40,338 detik. Pembuatan symlink file dilewati karena privilege. Junction Windows dan repo Git asli lulus |
| Linux container, Python 3.12.15 | 53 lulus dari 54 dalam 66,688 detik. Builder repo Git asli dilewati karena executable Git tidak tersedia. Uji symlink file asli lulus |
| Skill Creator | quick_validate.py menghasilkan Skill is valid! PyYAML sementara hanya untuk validator |

Semua 13 tes baru lulus pada kedua platform. Waktu di atas mencakup subprocess seluruh suite. Belum ada benchmark repo besar.

## Review syarat P1

| Syarat | Bukti yang diamati |
|---|---|
| Dua pembacaan identik | Run read berbeda, S002 berinduk S001, manifest_hash sama dan perubahan nol |
| Tanpa Git dan dengan Git | Fixture tanpa Git menggunakan lane local. Regresi [baseline](../P1.3/RESULTS.md) tetap memeriksa modifikasi tanpa commit dan file untracked pada HEAD tetap |
| File baru, perubahan profil dan file gagal dibaca | File baru terhitung. Perubahan ignore tidak memicu laporan delete palsu. PermissionError terkontrol, manifest rusak dan ignore tak terbaca tidak menggeser versi aktif |
| Target read-only | File fixture diberi mode read-only dan direktori POSIX diberi 0555. Read dengan ekspor berhasil. Audit hook Python memeriksa percobaan buka untuk tulis, operasi perubahan path dan koneksi SQLite ke target. Daftar file, mtime dan hash tetap sama. Ini bukan pelacakan seluruh syscall |
| Kerahasiaan dan tautan | Marker privat sintetis tidak muncul di stdout atau ekspor yang diuji. Label yang mirip gambar Markdown di-escape. Tautan folder reports ke target ditolak tanpa menimpa file target |
| Quick | Pembatas jumlah file, direktori dan kedalaman diuji. Preview tidak membuat database, tidak menggeser pointer dan tidak mengganti run terakhir |
| Status | Indeks kosong, basis data P1.3, pergantian lane, indeks rusak dan upaya gagal diuji. Status tidak memperbaiki atau memperbarui indeks. Freshness tetap unchecked atau unknown |
| Laporan | Ekspor S002 tidak menimpa S001. Ketika ekspor diblokir setelah commit, operasi partial memberi REPORT_NOT_SAVED dan versi tetap aktif |

## Catatan implementasi

- Sebelum implementasi read mengembalikan NOT_IMPLEMENTED. Uji pertama terhadap renderer gagal karena kapitalisasi kata Inventory. Pemeriksaan disesuaikan untuk menilai isi pernyataan batas inventaris serta ketiadaan AST tanpa bergantung pada kapitalisasi.
- Batas quick 64 percobaan baca sumber, 32 direktori dan kedalaman dua adalah pilihan awal. Nama dalam setiap direktori yang dikunjungi tetap dienumerasi. Penilaian performa perlu P7.
- Pembandingan read terbatas pada path dan hash induk dengan profil sama. Perubahan nama dihitung sebagai hapus dan tambah. P3 akan menangani perbandingan bebas antarversi.
- Akses Jev tidak tersedia. OPENROUTER_API_KEY tidak ditemukan dan tidak ada tool Jev terhubung. Tidak ada model pengganti. Implementasi memakai pustaka standar dan keputusan prototipe P0.
- macOS dan routing nyata enam host belum diuji. Tes komponen ini tidak mengubah 26 status penerimaan produk P0.4 menjadi PASS.
