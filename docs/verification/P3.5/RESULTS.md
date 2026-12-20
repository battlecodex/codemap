# P3.5 · Ketahanan snapshot dan penutupan P3

19 Desember 2026 · [Roadmap](../../../ROADMAP.md) · [Kontrak](../../contracts.md) · [Tes ketahanan](../../../tests/test_resilience.py) · [Pemeriksa H01–H12](check_phase.py)

**P3 selesai untuk riwayat dan graph statis lokal.** Dua masalah ditemukan pada implementasi P3.3. Peralihan branch menjelang commit masih bisa menerbitkan versi dan kehabisan ruang hanya dilaporkan sebagai STORAGE_ERROR. Keduanya berhasil direproduksi sebelum perbaikan. [Baseline P3.5](../../../skills/read-codebase/scripts/baseline.py) sekarang memeriksa kembali identitas Git pada validasi publikasi terakhir, membedakan STORAGE_FULL dan membuang ringkasan calon versi bila transaksi batal. Tidak ada aksi baru pada CLI.

Seluruh kasus memakai direktori sementara terpisah di ruang pengembangan atau tmpfs container. Tidak ada proyek contoh privat yang diakses. H09 membuat repositori Git baru di dalam fixture sementara. Pembuat fixture mengatur commit, perubahan antartahap dan gangguan. Skill tidak menjalankan aplikasi atau melakukan perubahan Git.

## Matriks riwayat

[Pemeriksa fase](check_phase.py) menolak tes gagal maupun dilewati. Jalankan dalam lingkungan yang memiliki Git dan kedua parser dengan versi yang ditetapkan. Tes menggunakan [sumber tiket](../../../tests/ticket_fixture.py), [linimasa](../P3.3/check_timeline.py), [tes CLI](../../../tests/test_history.py), [kesetaraan](../../../tests/test_equivalence.py) dan [tes gangguan](../../../tests/test_resilience.py).

| ID | Pemeriksaan | Hasil teramati |
|---|---|---|
| H01 | Read A tanpa Git | S001 tanpa parent, lima file. Show memuat graph dan bukti versi yang sama |
| H02 | Update B | S002 berinduk S001. Policy baru dan panggilan visible_rows terdeteksi. Deklarasi GET /tickets, dependensi require_user, field items, aplikasi dan sumber UI tetap sama pada fixture |
| H03 | Read penuh C | S003 berinduk S002. [S001 → S003](../P3.3/example/diff.md) mencatat empat file, S002 → S003 tiga file. Ada panggilan emit_audit. Tidak ada panggilan langsung ke record_audit |
| H04 | Update C tanpa perubahan | S004 berinduk S003, nol ekstraksi baru, graph dan hash sama, diff kosong pada dimensi yang tersedia. Tes CLI juga memeriksa deduplikasi di tabel objects |
| H05 | Panjang dan mtime tetap | Perubahan items ke other mengganti hash dan terdeteksi pada routes.py. Hanya satu file diekstrak lagi |
| H06 | Rename, hapus dan buat ulang | Perubahan store.py → repo.py terdeteksi. Saat file hilang, import menjadi unresolved dan bukti lama tidak berada di graph baru. Pembuatan ulang memulihkan graph. Show versi lama tetap mengikat bukti pada ID historis |
| H07 | Versi resolver dan alias | Versi resolver sintetis memicu PROFILE_CHANGED pada lima file A yang identik. Diff limited tanpa klaim perubahan arsitektur. Perubahan tsconfig memicu GLOBAL_CHANGE |
| H08 | Matikan proses update B sebelum commit | Worker berhenti sesudah menyiapkan pointer S002. Pembaca hanya melihat S001. Percobaan berikutnya menerbitkan satu S002 dengan dua ekstraksi baru |
| H09 | Git aktual, uncommitted dan untracked | Perubahan routes.py serta policy.py yang belum dilacak terbaca pada HEAD A. Pembuat fixture menyimpan B sebelum berpindah ke branch lain dari A. Parent branch baru kosong. Kembali ke main memulihkan S002 dan menerbitkan S004 dengan reuse. Satu ID proyek, rantai parent kosong, S001, kosong, S002 |
| H10 | Perubahan ignore dan penolakan akses baca | Ignore mengubah profil dan membatasi diff. Satu file tidak terbaca menghasilkan partial, satu kegagalan dan tanpa snapshot atau delta penghapusan. Sesudah akses pulih, update ulang memakai cache |
| H11 | Dependency masuk lalu dilepas | Inventaris dan graph akhir kembali ke A. Diff kedua ujung kosong walau versi antara tetap dapat dibuka |
| H12 | Import belum terselesaikan, tambah helper lalu putus siklus | Pemakai lama mendapat target tanpa perubahan sumber pemakai. Satu siklus muncul lalu hilang. Hasil sama dengan read bersih |

H02 memeriksa deklarasi pada fixture memakai AST dan kesamaan sumber. H05 memeriksa perubahan byte dan inventaris. Verifikasi ini tidak menyatakan produk sudah dapat mengekstrak kontrak HTTP, memprediksi kegagalan UI atau membuktikan eksekusi lintas layanan. Pengujian lapisan tersebut masuk P5 dan P6.

## Gangguan dan pemulihan

| Gangguan | Cara memicu | Invarian yang diperiksa |
|---|---|---|
| Ruang database habis | Batasi jumlah halaman ke ukuran saat ini setelah staging cache. Publikasikan graph berisi 200 fungsi melalui operasi SQLite asli | SQL mengembalikan SQLITE_FULL. Respons STORAGE_FULL. S001 dan cache tetap sama. Setelah batas koneksi uji dilepas, S002 terbaca dengan 201 simpul termasuk modul |
| Peralihan branch di akhir transaksi | Ganti HEAD sintetis setelah menulis pointer sementara namun sebelum commit | INPUT_UNSTABLE, tidak ada versi pada branch baru. Kembali ke branch semula lalu update menghasilkan S002 |
| Perubahan selama scan | Ubah file di antara dua lintasan sekali, lalu pada skenario lain ubah pada kedua percobaan | Kasus pertama mengulang dari awal dan memakai isi terakhir. Kasus kedua berhenti dengan INPUT_UNSTABLE. Setelah stabil, percobaan baru berhasil |
| Dua penulis | Jalankan CLI /update kedua dari proses lain saat pointer sementara sudah ditulis | BUSY untuk pesaing tanpa membuat run. Pembaca masih mendapatkan S001. Satu versi baru terbit, lalu reuse berhasil |
| Cache rusak disertai kesalahan sintaks | Rusak isi cache aktif dan masukkan sumber tidak valid | PARSE_ERROR mempertahankan riwayat. Setelah sumber diperbaiki, CACHE_INVALID memicu full, lalu reuse berhasil |
| Dua proyek bernama dan berisi sama | Dua root berbeda berbagi lokasi penyimpanan eksternal. Hapus sumber di satu proyek | ID proyek, cache, pointer dan isi S002 tetap terpisah. Kedua S001 dapat dibaca |
| Akses ditolak | Windows menyuntikkan PermissionError di pembacaan file. Linux non-root menggunakan chmod pada file sementara dan memulihkan izin | Tidak terbit versi parsial. Hash input, snapshot aktif dan cache diperiksa kembali |

Sebelum dan sesudah gangguan, pemeriksa membandingkan isi tabel objects, snapshots, active, syntax_cache dan run sukses serta menjalankan integrity_check. Upaya gagal dapat menambah catatan run tersendiri. Perubahan yang belum terbit tidak ikut dalam run.comparison. Bila RUN_NOT_SAVED muncul, catatan percobaan gagal belum tentu tersimpan. Kegagalan ekspor sesudah commit tetap mengikuti REPORT_NOT_SAVED.

Pengujian menggunakan [PRAGMA max_page_count SQLite](https://www.sqlite.org/pragma.html#pragma_max_page_count) pada satu koneksi fixture dan memeriksa [perilaku transaksi saat SQLITE_FULL](https://www.sqlite.org/lang_transaction.html). Tidak ada pengisian disk komputer. Kehilangan daya, kerusakan media dan disk fisik penuh belum diuji. Pemeriksaan Git dan dua lintasan file mempersempit jeda perubahan. Tidak tersedia snapshot filesystem atomik. Git dirty dan dukungan linked worktree tetap memiliki batas yang dicatat di handoff.

## Hasil eksekusi

- Windows, Python 3.12.10 dan SQLite 3.49.1. Dua tes awal gagal sesuai reproduksi di atas, lalu keduanya lulus sesudah perbaikan. Seluruh 12 tes ketahanan lulus dalam 5,529 detik. Setelah penyesuaian tes akses untuk pengguna Linux biasa, pemeriksa fase H01–H12 lulus 23/23 tanpa dilewati dalam 71,588 detik.
- Regresi Windows dalam 283,155 detik mencakup 146 tes. Sebanyak 145 lulus dan satu tes symlink dilewati karena hak akses Windows.
- Linux x86-64, Python 3.12.15 dan SQLite 3.46.1. Dari 146 tes dalam 415,404 detik, 144 lulus termasuk symlink dan penolakan akses baca riil. Dua tes yang memerlukan Git dilewati karena Git tidak tersedia dalam image. Keduanya lulus di Windows.
- Regresi dokumen P0.2 dan P0.4 lulus. Semua 26 kasus penerimaan produk tetap NOT_RUN. Pengujian P2.2–P2.4, pemeriksa lane P3.1, 64 modul P3.2 dan linimasa P3.3 lulus. P3.4 mengulang 31 pasangan dengan 14 full, 15 incremental dan dua reuse dalam 68,332 detik untuk seluruh sembilan tes.
- Validasi Skill Creator lulus dengan PyYAML 6.0.3 sementara. Jev tidak dapat dikonsultasikan karena kredensial OpenRouter tidak tersedia. Tidak ada keputusan Jev atau penggunaan model pengganti.

## Reproduksi

Dari root pengembangan di PowerShell, gunakan [lingkungan parser P2.1](../P2.1/RESULTS.md) dan Git. Pemeriksa pertama menjalankan matriks dengan syarat semua kasus terpilih benar-benar dieksekusi. Penghitungan antarperintah tumpang tindih dan tidak boleh dijumlahkan sebagai jumlah tes unik.

```powershell
.venv\Scripts\python.exe -I -B docs/verification/P3.5/check_phase.py
.venv\Scripts\python.exe -I -B tests/test_resilience.py -v
.venv\Scripts\python.exe -B -m unittest discover -s tests -v
python -B docs/verification/P0.2/check_examples.py
python -B docs/verification/P0.4/check_acceptance.py
python -I -B docs/verification/P2.2/check_cycles.py
python -I -B docs/verification/P2.3/check_graph.py
python -I -B research/interop/P2.4/test_probe.py
.venv\Scripts\python.exe -I -B research/interop/P2.4/check_core.py
python -I -B docs/verification/P3.1/check_lanes.py
.venv\Scripts\python.exe -I -B docs/verification/P3.2/check_changes.py
.venv\Scripts\python.exe -I -B docs/verification/P3.3/check_timeline.py
python -I -B docs/verification/P3.4/check_isolation.py
.venv\Scripts\python.exe -I -B docs/verification/P3.4/check_equivalence.py
```

Untuk Linux x86-64, siapkan image Python 3.12 slim lokal dan wheel sesuai versi yang ditetapkan. Regresi penuh dijalankan tanpa jaringan sebagai pengguna biasa dengan input hanya baca serta salinan kerja di tmpfs. Git tidak disediakan oleh image ini.

```powershell
python -B -s -m pip --disable-pip-version-check download --no-cache-dir --only-binary=:all: --platform manylinux2014_x86_64 --platform manylinux_2_28_x86_64 --platform manylinux_2_17_x86_64 --python-version 312 --implementation cp --abi cp312 --abi abi3 -d .p35-probe/linux -r skills/read-codebase/scripts/requirements-structural.txt
docker run --rm --pull=never --network none --read-only --cap-drop ALL --security-opt no-new-privileges --user 65534:65534 --tmpfs /tmp:rw,exec,nosuid,size=96m --mount "type=bind,source=$PWD\skills,target=/src/skills,readonly" --mount "type=bind,source=$PWD\tests,target=/src/tests,readonly" --mount "type=bind,source=$PWD\.p35-probe\linux,target=/wheels,readonly" python:3.12-slim python -I -B -c "import shutil,os,unittest,sys,subprocess;import sqlite3;print(sys.version,sqlite3.sqlite_version,flush=True);subprocess.run(['python','-m','venv','--without-pip','/tmp/env'],check=True);subprocess.run(['python','-m','pip','--python','/tmp/env','--disable-pip-version-check','install','--no-compile','--no-cache-dir','--no-index','--find-links','/wheels','-r','/src/skills/read-codebase/scripts/requirements-structural.txt'],check=True);shutil.copytree('/src','/tmp/test');os.chdir('/tmp/test');subprocess.run(['/tmp/env/bin/python','-I','-B','-c','import tree_sitter,tree_sitter_typescript'],check=True);os.execv('/tmp/env/bin/python',['/tmp/env/bin/python','-B','-m','unittest','discover','-s','tests','-v'])"
```

## Berikutnya

P4.1 akan menghasilkan diagram Mermaid dan tabel teks dari fakta graph untuk versi terpilih. Pertahankan ID snapshot, arah relasi, asal bukti dan batas inferensi yang sama pada kedua keluaran.
