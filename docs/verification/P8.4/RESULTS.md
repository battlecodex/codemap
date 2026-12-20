# P8.4 · Portabilitas core

20 Desember 2026 · **BLOCKED** · Core lulus di Windows dan Linux. Pengguna menunda macOS sampai repo siap.

[Perbandingan lintas OS](check_core.py) · [Acuan sintetis](expected.json) · [Matriks klien P8.3](../P8.3/RESULTS.md) · [Roadmap](../../../ROADMAP.md)

## Hasil aktual

| Lingkungan core | Python · SQLite | Perbandingan | Regresi |
|---|---|---|---|
| Windows 11 x64 | 3.12.10 · 3.49.1 | Lulus | [295 lulus, 1 dilewati](windows.txt) · 400,94 detik |
| Linux x86_64, Docker `python:3.12-slim` di WSL 2 | 3.12.15 · 3.46.1 | Lulus | 293 lulus, 3 dilewati setelah pengulangan terarah |
| macOS 15 ARM64 | Target Python 3.12 | Pending | Menunggu repo siap sesuai arahan pengguna |

Windows melewati `test_file_symlink` karena izin pembuatan symlink file tidak tersedia. [Pemeriksaan Linux](linux-skip.txt) menunjukkan tes symlink yang sama lulus. Dua kasus Git dilewati di image slim karena Git tidak terpasang. Satu tes penghitung proses hanya berlaku di Windows.

Pada [regresi pertama Linux](linux-first.txt) 31 modul berjalan dalam 509,31 detik. Sebanyak 292 tes lulus, 3 dilewati dan 1 error. Daftar input Docker belum menyertakan `P7.2/check_results.py` yang diimpor pemeriksa P7.3. Setelah menambahkan mount read-only tersebut, [pengulangan modul terdampak](linux-retry.txt) lulus dengan 3 tes berhasil dan 1 dilewati. Perbandingan core juga lulus ulang. Angka akhir menggabungkan 30 modul sebelumnya dengan hasil pengulangan satu modul. Tidak ada perubahan ke core atau ke ekspektasi tes regresi.

[Pemeriksaan Git tambahan](wsl-git.txt) di Ubuntu 26.04.1 WSL 2 dengan Python 3.14.4 dan Git 2.53.0 meluluskan `test_real_git_fixture_remains_unchanged`. Hasil ini terpisah dari jumlah di atas. Interpreter tersebut memberi peringatan deprekasi untuk `Path.is_reserved()` di [git_metadata.py](../../../skills/read-codebase/scripts/git_metadata.py). Tinjau sebelum memperluas versi Python yang didukung.

Perbandingan hanya menjalankan core dan helper lokal. Pada Windows, kombinasi klien yang diuji sebelumnya tercatat terpisah di [P8.3](../P8.3/RESULTS.md). Di Linux tidak ada aplikasi host yang diuji. Bukti Linux berasal dari lingkungan Docker Desktop dengan kernel WSL 2. Tidak ada klaim pengujian pada instalasi Linux desktop, Mac, atau pemindahan basis data SQLite antarmesin.

## Yang dibandingkan

[Pemeriksa](check_core.py) memanggil helper dari instalasi Python 3.12 dengan parser sesuai [versi terkunci](../../../skills/read-codebase/scripts/requirements-structural.txt). Direktori proyek dan penyimpanan berada di lokasi sementara terpisah. Fixture memuat Python, TypeScript dan TSX. Isi file ditulis sebagai byte UTF-8 agar pengaturan akhir baris Git tidak mengubah data uji.

| Snapshot | Sumber [tiket](../../../tests/ticket_fixture.py) | Hasil yang diperiksa |
|---|---|---|
| S001 | A | Pembacaan awal lima file |
| S002 | B | Dua file diurai saat kebijakan akses dipindahkan |
| S003 | C | Tiga file diurai saat publisher dan worker ditambahkan |
| S004 | C tetap | Nol file diurai, hash graph sama dengan S003 |
| S005 | C dengan kedalaman `deep` | Bukti alur Board, pemeriksaan freshness, Markdown, pembuatan viewer dan ekspor JSON |

Pada empat langkah pertama, [pemeriksa kesetaraan](../../../tests/equivalence.py) membandingkan setiap update dengan pembacaan penuh pada indeks baru. Ia juga memeriksa objek yang disimpan dalam SQLite dan percobaan penulisan ke proyek uji. Tahap berikutnya memeriksa hubungan induk pada history, empat file pada diff S001 ke S003, kandidat HTTP yang belum terverifikasi dan langkah event. Viewer diperiksa sebagai berkas HTML. Tes ini tidak menjalankan browser.

[Hasil dua platform](platforms.json) memiliki SHA-256 gabungan yang sama, `1e6152a3a8dc086f8f13cd1e6ab1c6ccf1037e093eeab944a9bbde1ef4eee891`. Nilai ini merangkum hash graph dan daftar file untuk S001 sampai S004, mode dan jumlah file yang diurai, graph S005, hasil flow dan daftar perubahan file. Lokasi absolut dan waktu proses tidak masuk perbandingan. [Kontrol negatif](negative.txt) mengganti hash graph S003 dengan nol di memori. Pemeriksa menolak perbedaan itu dan file acuan tetap sama.

Nilai acuan dibuat di Windows dengan `--emit`, diperiksa dan disimpan di `expected.json`. Perintah biasa membaca acuan dan berhenti bila ada perbedaan. Saat format berubah, telusuri penyebabnya dan bandingkan hasil pada OS berbeda sebelum memperbarui acuan. Jangan mengganti acuan otomatis saat tes gagal.

## Menjalankan ulang

Dari root checkout, gunakan interpreter Python 3.12 dalam lingkungan terisolasi. Di Windows, `python` di bawah dapat diganti dengan `.venv\Scripts\python.exe`. Di macOS atau Linux gunakan Python dari virtualenv aktif.

```text
python -I -B -m pip install --only-binary=:all: -r skills/read-codebase/scripts/requirements-structural.txt
python -I -B docs/verification/P8.4/check_core.py
python -I -B -m unittest discover -s tests -v
```

### Docker Linux dari Windows

[Runner PowerShell](run_linux.ps1) mengharapkan image lokal `python:3.12-slim` dan dua wheel Linux di `.venv/p84-linux`. Jalankan perintah pertama hanya bila wheel belum tersedia. Opsi `-Regression` menambahkan suite tes setelah perbandingan acuan.

```powershell
python -I -B -m pip --disable-pip-version-check download --only-binary=:all: --no-cache-dir --dest .venv/p84-linux --python-version 312 --platform manylinux_2_28_x86_64 --platform manylinux_2_17_x86_64 --platform manylinux2014_x86_64 --abi cp312 --implementation cp --retries 1 --timeout 12 --index-url https://pypi.org/simple -r skills/read-codebase/scripts/requirements-structural.txt
& .\docs\verification\P8.4\run_linux.ps1 -Regression
```

Perintah pengulangan terarah memakai `-Regression -Pattern test_benchmark_repeat.py`. Container berjalan tanpa jaringan sebagai UID 65534. Ia hanya membaca folder skill, adapter, tes, berkas acuan publik yang dipilih dan dua wheel. Salinan pengujian dan virtualenv Linux dibuat di tmpfs dan hilang saat container berakhir. Regresi lokal dicatat per modul dengan tiga pekerja. Perintah reproduksi menjalankan discovery berurutan sehingga durasi bisa berbeda.

Sejak [P9.4](../P9.4/RESULTS.md), opsi `-ReleaseChecks` menjalankan pembanding, regresi per modul dan pengujian paket bersih di Linux. Untuk uji ini, pilih opsi tersebut tanpa `-Regression`. Pemeriksaan daftar file rilis berjalan terpisah di checkout lengkap.

### macOS dan GitHub Actions

[Resolusi dependensi macOS](macos-dry-run.txt) dilakukan dari Windows dengan `pip install --dry-run --ignore-installed` untuk CPython 3.12 dan ARM64. Kedua wheel dapat ditemukan. Impor modul, pembacaan filesystem dan operasi SQLite di Mac masih perlu diuji.

[Workflow manual](../../../.github/workflows/core-portability.yml) menargetkan Windows, Ubuntu dan macOS ARM64 sesuai [daftar runner GitHub](https://docs.github.com/en/actions/reference/runners/github-hosted-runners). Setelah tersedia di branch default, jalankan melalui [workflow_dispatch](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow) dan catat commit, OS, Python, SQLite, hasil perbandingan, jumlah tes serta alasan skip. Struktur YAML, pemicu manual, izin baca, tiga label runner dan urutan langkah diperiksa secara lokal. Eksekusi workflow belum diuji. Tidak ada push, eksekusi GitHub Actions atau unggahan artefak.

Jev tidak tersedia karena kunci OpenRouter tidak terdeteksi. Tidak ada penilaian dari model pengganti.
