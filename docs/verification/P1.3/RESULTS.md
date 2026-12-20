# P1.3 · Snapshot inventaris

18 Desember 2026 · [Kontrak](../../contracts.md) · [Tes baseline](../../../tests/test_baseline.py) · [Roadmap](../../../ROADMAP.md)

**Selesai untuk profil inventaris.** [Baseline](../../../skills/read-codebase/scripts/baseline.py) memeriksa hasil pemindaian, [pembaca Git](../../../skills/read-codebase/scripts/git_metadata.py) mengambil referensi lokal bila tersedia dan [penyimpanan SQLite](../../../skills/read-codebase/scripts/snapshot_store.py) memublikasikan versi di luar root. Tidak ada pemindaian maupun perubahan pada proyek contoh privat.

## Reproduksi

Jalankan dari root pengembangan. Tes membuat salinan sintetis di direktori sementara yang terpisah dari lokasi indeks. Hanya pembuat fixture Git yang menginisialisasi repositori baru di direktori sementara. Scanner tidak menjalankan Git.

```powershell
python -B tests/test_baseline.py -v
python -B -m unittest discover -s tests -v
python -B docs/verification/P0.2/check_examples.py
python -B docs/verification/P0.4/check_acceptance.py
```

Uji lintas platform memakai image Python lokal yang sudah tersedia. Direktori host dipasang hanya baca. Fixture dan basis data sementara berada di RAM container.

```powershell
docker run --rm --pull=never --network none --read-only --cap-drop ALL --security-opt no-new-privileges --user 65534:65534 --tmpfs /tmp:rw,noexec,nosuid,size=96m --mount "type=bind,source=$PWD\skills,target=/src/skills,readonly" --mount "type=bind,source=$PWD\tests,target=/src/tests,readonly" python:3.12-slim python -I -B -c "import shutil,os,unittest,sys;print(sys.version);shutil.copytree('/src','/tmp/test');os.chdir('/tmp/test');suite=unittest.defaultTestLoader.discover('tests');sys.exit(not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful())"
```

| Lingkungan | Hasil |
|---|---|
| Windows AMD64, Python 3.12.10, Git 2.54.0.windows.1 | 41 tes dalam 24,178 detik. 40 lulus termasuk 14 tes baseline. Tes symlink file asli dilewati karena privilege Windows. Junction asli lulus |
| Linux container, Python 3.12.15 | 41 tes dalam 48,015 detik. 40 lulus termasuk symlink file asli. Tes builder Git asli dilewati karena executable Git tidak terpasang. Uji referensi sintetis tetap lulus |
| Skill Creator | quick_validate.py menghasilkan Skill is valid! PyYAML 6.0.3 hanya digunakan sementara untuk validator |
| Pemeriksaan dokumen | P0.2 lulus untuk 8 blok JSON, 4 hash, 5 run dan 10 kasus negatif. P0.4 lulus untuk 26 pasangan acuan dan 6 kontrol negatif. Tidak ada penilaian produk P0.4 |

## Temuan yang bisa diperiksa

| Kondisi | Hasil |
|---|---|
| Byte mentah, BOM, CRLF, nama Unicode dan file kosong | Hash per file cocok dengan perhitungan SHA-256 independen. Hash manifest, profil dan graph dapat dihitung ulang. Versi dibaca lagi setelah koneksi ditutup |
| Dua pembacaan identik lalu modifikasi dengan ukuran dan mtime tetap | S001 dan S002 memiliki run berbeda, S002 berinduk S001. Hanya tiga objek bersama untuk daftar file, profil dan graph. Hash berubah pada S003 dan S001 tetap dapat dimuat |
| Nama direktori sama di dua lokasi | Project berbeda walaupun manifest identik. Alias path kanonik tetap menghasilkan ID yang sama meskipun direktori data berganti |
| Ignore dan privasi | Komentar ignore tidak mengubah config_hash. Aturan efektif baru mengubahnya walau daftar file sama. Marker sintetis pada isi sumber, file privat dan pola ignore tidak ditemukan di manifest atau byte database |
| Git | Di repositori sementara dengan commit nyata, modifikasi lokal dan file untracked terdeteksi tanpa perubahan HEAD. Daftar, mtime dan hash file target termasuk metadata Git tetap sama. Uji terpisah memeriksa loose refs, packed-refs, branch berbeda, detached HEAD dan kembali ke induk lane awal |
| Partial dan error | Manifest dependency rusak dan aturan ignore rusak tidak memajukan pointer. Tiga upaya ok, partial dan error tercatat terpisah, hanya satu snapshot |
| Sumber berubah saat dibaca | Satu perubahan sementara pulih lewat pengulangan. Perubahan terus-menerus berhenti setelah dua pasangan pemeriksaan dengan INPUT_UNSTABLE dan versi lama tetap aktif |
| Konflik dan integritas | Koneksi penulis kedua serta base yang sudah berganti menghasilkan BUSY. Exception buatan sebelum pemindahan pointer membatalkan transaksi. Objek induk yang dirusak terdeteksi sebagai INDEX_CORRUPT |
| Batas filesystem | Output di bawah target, tautan ke target pada folder ID proyek dan hardlink berbahaya pada file journal ditolak. Mode inventory dan check tidak membuat indeks. Paket salinan berjalan dengan -I -B dari direktori berbeda |

## Batas bukti

- Tes awal sebelum implementasi berhenti karena modul baseline belum ada. Suite akhir memakai 11 tes CLI, 16 tes scanner dan 14 tes baseline. Durasi di atas adalah waktu seluruh suite, bukan benchmark pemindaian.
- Git bersifat opsional. Metadata dirty bernilai null. Pembaca tidak menjalankan filter atau membaca indeks melalui git status. Linked worktree yang memakai .git berupa file belum memiliki identifikasi branch. Referensi format diperiksa pada [Git repository layout](https://git-scm.com/docs/gitrepository-layout).
- Dua lintasan mengurangi risiko input berubah, tanpa jaminan snapshot filesystem simultan. Konflik penulis diuji dengan koneksi terpisah dan simulasi interleaving. Crash OS, disk penuh, proses penulis independen, beban besar dan macOS belum diuji. Lihat [transaksi sqlite3 Python](https://docs.python.org/3.12/library/sqlite3.html) dan [atomic commit SQLite](https://www.sqlite.org/atomiccommit.html).
- Hash graph saat ini merujuk empat daftar kosong. Tidak ada analisis AST, histori teks kode, pembanding versi atau update inkremental. CLI read, quick dan status tetap di P1.4.
- Integrasi Jev belum tersedia pada sesi ini. OPENROUTER_API_KEY tidak ditemukan dan tidak ada tool Jev terhubung. Implementasi mengikuti kontrak P0.2 dan pilihan P0.3 tanpa provider pengganti.
