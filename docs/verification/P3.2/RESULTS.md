# P3.2 · Perubahan file, dampak dependensi dan cache sintaks

19 Desember 2026 · [Roadmap](../../../ROADMAP.md) · [Kontrak](../../contracts.md) · [Contoh JSON](example/delta.json)

**P3.2 selesai.** Dua `read` penuh melalui CLI menghasilkan daftar perubahan terhadap parent di JSON dan ringkasan di Markdown. Mesin internal memverifikasi cache dan mengekstrak ulang hanya modul yang memerlukannya saat update kompatibel. Akses pengguna ke `update`, `history`, `show` dan `diff` tetap dijadwalkan di P3.3. Semua pengujian memakai fixture sintetis. Proyek contoh privat tidak diakses.

## Apa yang dibuktikan

[Contoh S001 → S002](example/delta.json) diambil oleh [pemeriksa](check_changes.py) dari respons CLI publik. Dari enam file awal, perubahan `rules.py` berpotensi memengaruhi `service.py` lalu `app.py`. File `unrelated.py` tetap di luar hasil. `old.py` menjadi `new.py` dengan isi unik yang sama. `worker.py` masuk dan `gone.py` keluar. Karena kompatibilitas P1.4, hitungan mentah menyebut dua tambah dan dua hapus. Daftar `delta` memisahkan satu rename dari tiap sisi. Pemeriksa juga mencocokkan report.json dengan stdout dan memeriksa INDEX.md.

| Kasus sintetis | Hasil |
|---|---|
| H05, isi diganti dengan ukuran dan mtime sama | Hash berubah. Hanya satu dari tiga modul diparse ulang. Pemakai ditandai dan modul terpisah tetap di luar dampak |
| H06 sebagian, pindah dan hapus | Rename memerlukan hash unik di kedua inventaris. Jika salinan identik masih ada di path lain, pasangan tetap ditampilkan sebagai tambah dan hapus yang ambigu. Simpul path lama hilang dari graph baru |
| H07, alias dan versi parser | Perubahan tsconfig memicu GLOBAL_CHANGE. Perubahan versi extractor memicu PROFILE_CHANGED. Ekstraksi penuh dan perbandingan ditahan |
| H10 sebagian, aturan ignore dan ukuran | File yang keluar dari cakupan tidak muncul sebagai penghapusan. Hash pengecualian tidak memuat nama mentah |
| H12, target muncul lalu hilang | Import yang belum terselesaikan menjadi siklus, lalu kembali unresolved. Dampak tetap merambat sampai pemakai tidak langsung. Perubahan missing_symbol menjadi ambiguous_module terdeteksi meski tidak ada relasi langsung ke simbol tujuan |
| Siklus besar | Traversal iteratif dari satu path menjangkau tepat 2.999 pemakai lain pada siklus 3.000 modul dan melewati satu modul terpisah |
| Isolasi dan rollback | Dua branch tidak bertukar cache. Kegagalan setelah staging tidak mengganti cache lama. Binding lokal yang menutupi nama fungsi tetap dianggap unresolved |
| Integritas | Cache hilang atau checksum berbeda memicu CACHE_INVALID dan ekstraksi ulang. Objek graph historis rusak menghasilkan INDEX_CORRUPT dan menghentikan publikasi |

Tujuh tes awal gagal pada versi P3.1. Kolom delta dan cache belum tersedia, alasan invalidasi belum dicatat dan ketiga modul diparse lagi. [Tes P3.2](../../../tests/test_changes.py) menambah pemeriksaan kegagalan dan isolasi hingga 12 kasus. Beberapa skenario membandingkan graph, analisis, cakupan, file, profil dan hash dengan read independen di indeks kosong. Pemeriksaan ini belum mencakup seluruh matriks P3.4 dan P3.5.

## Biaya yang diukur di Windows

Satu modul berisi fungsi yang dipanggil 63 modul lain. Hanya satu byte dalam modul bersama berubah. Jumlah ekstraksi diukur lewat pemanggilan langsung parser Python. Waktu mencakup pemanggilan `baseline.create` sampai hasil kembali dalam proses yang sama. Dua pengukuran lokal berlangsung saat pekerjaan lain berjalan.

| Operasi | Ekstraksi | Dari cache | Putaran 1 | Putaran 2 |
|---|---:|---:|---:|---:|
| Read pertama | 64 | 0 | 500 ms | 759 ms |
| Update internal satu perubahan | 1 | 63 | 434 ms | 460 ms |
| Update internal tanpa perubahan | 0 | 64 | 425 ms | 327 ms |
| Read independen di indeks kosong | 64 | 0 | 464 ms | 368 ms |

Graph hasil kedua update identik dengan graph pembanding. Jumlah ekstraksi turun, tetapi pada putaran kedua update dengan satu perubahan lebih lambat dari read pembanding. Belum ada kesimpulan kecepatan pada repositori besar. Dua lintasan hashing, pembacaan dan validasi cache, resolusi graph global dan publikasi tetap memerlukan waktu. Cache menyimpan fakta sintaks privat untuk versi aktif setiap lane sehingga perlu anggaran ruang dan memori. Belum ada pengukuran puncak memori atau retensi banyak lane.

## Regresi

- Windows 64-bit dengan Python 3.12.10 dan SQLite 3.49.1 menjalankan 116 tes dalam 135,517 detik. Sebanyak 115 lulus. Hak symlink tidak tersedia untuk satu kasus. Fixture Git asli lulus.
- Linux x86-64 dengan Python 3.12.15 dan SQLite 3.46.1 menjalankan 116 tes dalam 233,353 detik. Sebanyak 115 lulus. Git tidak tersedia di image untuk satu kasus. Tes symlink nyata lulus.
- Pemeriksaan CLI Windows tambahan memakai dua versi mod.py. Setelah fungsi diganti, graph export --at S001 masih sama, status menunjukkan S002 dan cache hanya berisi sintaks versi kedua tanpa penanda komentar. Perintah update menghasilkan NOT_IMPLEMENTED. Direktori sumber hanya berisi file sintetis yang disiapkan.
- Pemeriksa P0.2 dan P0.4 lulus untuk delapan blok JSON, empat hash, lima run, sepuluh kasus negatif, 26 pasangan dan enam kontrol negatif. Ke-26 kasus penerimaan produk tetap NOT_RUN.
- Pemeriksa P2.2, P2.3 dan P2.4 lulus, termasuk 1.000 graph, siklus 10.000 modul, batas traversal 10.000 edge, ekspor versi lama, 11 tes pembandingan dan 11 dari 11 relasi core. Pemeriksaan tiga lane P3.1 juga lulus.
- Validasi Skill Creator lulus dengan PyYAML 6.0.3 dalam direktori sementara. Tidak ada dependensi runtime baru. Jev tidak dapat dikonsultasikan karena kredensial OpenRouter tidak tersedia. Tidak memakai model pengganti.

## Reproduksi

Gunakan PowerShell dari root pengembangan dan [lingkungan Python P2.1](../P2.1/RESULTS.md). Pemeriksa contoh membangun dan menghapus fixture sementara sendiri. Berkas contoh yang sudah ada hanya dibaca. Untuk menghasilkan contoh pertama kali digunakan `--save-example` dengan pembuatan eksklusif.

```powershell
.venv\Scripts\python.exe -B tests/test_changes.py -v
.venv\Scripts\python.exe -B -m unittest discover -s tests -v
python -B docs/verification/P0.2/check_examples.py
python -B docs/verification/P0.4/check_acceptance.py
python -I -B docs/verification/P2.2/check_cycles.py
python -I -B docs/verification/P2.3/check_graph.py
python -I -B research/interop/P2.4/test_probe.py
.venv\Scripts\python.exe -I -B research/interop/P2.4/check_core.py
python -I -B docs/verification/P3.1/check_lanes.py
.venv\Scripts\python.exe -I -B docs/verification/P3.2/check_changes.py
```

Untuk Linux x86-64, siapkan image Python 3.12 slim lokal dan unduh wheel terpin sebelum menjalankan tes tanpa jaringan. Folder skill, tes dan wheel dipasang dengan akses baca saja. Salinan tes berada di tmpfs.

```powershell
python -B -s -m pip --disable-pip-version-check download --no-cache-dir --only-binary=:all: --platform manylinux2014_x86_64 --platform manylinux_2_28_x86_64 --platform manylinux_2_17_x86_64 --python-version 312 --implementation cp --abi cp312 --abi abi3 -d .p32-probe/linux -r skills/read-codebase/scripts/requirements-structural.txt
docker run --rm --pull=never --network none --read-only --cap-drop ALL --security-opt no-new-privileges --user 65534:65534 --tmpfs /tmp:rw,exec,nosuid,size=96m --mount "type=bind,source=$PWD\skills,target=/src/skills,readonly" --mount "type=bind,source=$PWD\tests,target=/src/tests,readonly" --mount "type=bind,source=$PWD\.p32-probe\linux,target=/wheels,readonly" python:3.12-slim python -I -B -c "import shutil,os,unittest,sys,subprocess;import sqlite3;print(sys.version,sqlite3.sqlite_version,flush=True);subprocess.run(['python','-m','venv','--without-pip','/tmp/env'],check=True);subprocess.run(['python','-m','pip','--python','/tmp/env','--disable-pip-version-check','install','--no-compile','--no-cache-dir','--no-index','--find-links','/wheels','-r','/src/skills/read-codebase/scripts/requirements-structural.txt'],check=True);shutil.copytree('/src','/tmp/test');os.chdir('/tmp/test');subprocess.run(['/tmp/env/bin/python','-I','-B','-c','import tree_sitter,tree_sitter_typescript'],check=True);os.execv('/tmp/env/bin/python',['/tmp/env/bin/python','-B','-m','unittest','discover','-s','tests','-v'])"
```

## Titik integrasi

- [Pembanding](../../../skills/read-codebase/scripts/changes.py) memisahkan rename dan menghitung dampak memakai kedua graph. [Laporan](../../../skills/read-codebase/scripts/reports.py) membatasi pratinjau panjang.
- [Inventory](../../../skills/read-codebase/scripts/inventory.py) mencatat sidik jari pengecualian. [Baseline](../../../skills/read-codebase/scripts/baseline.py) memutuskan apakah cache dapat diambil dan memeriksa kestabilan input.
- [Structure](../../../skills/read-codebase/scripts/structure.py) menyimpan sintaks sebelum resolver mengubah binding. [Store](../../../skills/read-codebase/scripts/snapshot_store.py) menyertakan checksum cache pada header internal dan mengganti entri per lane dalam transaksi yang sama. Cache aktif tidak dipakai untuk menjawab kueri historis.
