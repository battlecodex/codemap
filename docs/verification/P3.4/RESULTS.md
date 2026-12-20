# P3.4 · Kesetaraan update dan read penuh

19 Desember 2026 · [Roadmap](../../../ROADMAP.md) · [Matriks 31 pasangan](matrix.md) · [Pemeriksa](check_equivalence.py)

**Seluruh 31 hasil update cocok dengan read penuh dari indeks kosong pada keadaan input yang sama.** Ada 15 operasi incremental, 2 reuse dan 14 full. Dari 14 full, sembilan membuat baseline, empat mengikuti perubahan profil atau cakupan dan satu mengikuti penggantian konfigurasi resolver. Pemeriksaan ini menambah tes dan dokumentasi. Implementasi CLI tetap P3.3. Tidak ada proyek privat yang diakses.

## Bukti utama

[Fixture tiket](../../../tests/ticket_fixture.py) dipakai bersama oleh [linimasa P3.3](../P3.3/check_timeline.py) dan [tes P3.4](../../../tests/test_equivalence.py). P3.3 menggunakan read penuh saat masuk C. P3.4 menguji B → C melalui update dan membandingkannya dengan read penuh yang baru.

| Keadaan | Ekstraksi baru | Dari cache | Simpul | Relasi | Bukti | Unresolved |
|---|---:|---:|---:|---:|---:|---:|
| A · baseline | 5 | 0 | 18 | 18 | 33 | 10 |
| B · aturan akses dipindahkan | 2 | 4 | 21 | 22 | 38 | 10 |
| C · modul audit masuk | 3 | 5 | 25 | 26 | 47 | 13 |
| C · tanpa perubahan | 0 | 8 | 25 | 26 | 47 | 13 |

Jumlah sama belum cukup untuk lulus. Pemeriksa mencocokkan setiap fakta dan referensi dengan urutan aslinya. Pada C ada 13 temuan unresolved yang juga muncul pada read penuh. Ini mencakup keterbatasan resolusi statis. Kecocokan ini tidak membuktikan seluruh dependensi telah ditemukan atau event diterima worker.

## Cara menjaga pembanding tetap independen

1. [Pembanding khusus tes](../../../tests/equivalence.py) membuat dua proses Python terisolasi per pasangan. Keduanya menjalankan helper CLI yang sama dengan root dan profil eksplisit yang sama. Hanya update yang membawa indeks dari tahap sebelumnya. Setiap skenario mulai dengan riwayat sendiri di direktori sementara.
2. Pembanding menolak direktori referensi yang sudah ada atau bertumpang tindih dengan lokasi riwayat. Proses read harus menghasilkan S001 dengan parent dan base kosong, actual full dan nol pemakaian cache. Audit Python menolak koneksi SQLite di luar lokasi data proses tersebut.
3. Daftar path, waktu modifikasi dan hash byte file target diperiksa sebelum dan sesudah kedua proses. Perubahan fixture sengaja dilakukan di luar interval ini. Audit juga memeriksa percobaan tulis dari operasi Python yang dipantau. Pada pemeriksaan tambahan, dua percobaan buatan untuk menulis file dan membuka indeks lain terdeteksi walaupun pemanggil menangkap exception. Audit Python tidak menjamin isolasi seluruh panggilan sistem native.
4. Koneksi SQLite hanya baca memeriksa pointer aktif, checksum header, manifest dan objek terbit terhadap keluaran CLI. Pemeriksa menghitung ulang SHA-256 untuk inventaris, profil dan graph. Hash file juga dicocokkan dengan byte fixture. ID bukti harus merujuk ke path dan hash yang tepat. Referensi simpul serta anggota siklus harus tersedia.
5. Bandingkan skema, lane, metadata Git, profil efektif, inventaris, cakupan, analisis, bahasa, stack, kategori pemangkasan dan seluruh isi graph. Ini mencakup nodes, edges, imports, exports, evidence, unresolved serta cycles. Urutan dan duplikasi yang diterbitkan tetap terlihat. Abaikan identitas proyek dan run, ID snapshot, parent, waktu, metrik biaya, ringkasan terhadap induk dan narasi. Mode, alasan, parent dan hitungan ekstraksi diuji secara terpisah pada sisi update.

## Cakupan tambahan

| Skenario | Hasil |
|---|---|
| H05 | Penggantian items dengan other terdeteksi lewat hash walau ukuran dan mtime tetap. Pemeriksaan kontrak HTTP menunggu P5 |
| H06 | Rename unik store.py ke repo.py, hapus dan buat ulang. Saat file hilang, import berstatus unresolved tanpa bukti file lama. Setelah dikembalikan, graph identik dengan keadaan setelah rename |
| H07 sebagian | Re-export menuju sumber baru mengubah target panggilan TSX. Perubahan tsconfig memicu GLOBAL_CHANGE. Penggantian versi extractor pada byte tetap diuji terpisah di P3.2 |
| H10 sebagian | Ignore store.py dan pemulihan aturan memicu PROFILE_CHANGED. Perubahan cakupan tidak dilaporkan sebagai delete |
| H11 | A → B → A memulihkan graph dan manifest_hash awal |
| H12 | Import yang hilang terselesaikan saat helper ditambah. Satu siklus muncul lalu hilang saat import balik dilepas |
| Inventory | File Markdown berubah, update identik, lalu dua kali peralihan kedalaman profil |
| Bukti | Pergeseran baris dan penghapusan pemanggilan diuji secara terpisah dari perubahan jumlah simpul |

### Kontrol pemeriksa

Pada salinan hasil di memori, tes memasukkan kembali bukti dari sebelum pergeseran baris dan relasi calls yang telah dihapus. Graph_hash dihitung ulang pada kedua salinan. Pemeriksa menolaknya pada graph.evidence dan graph.edges. Kontrol lain mengganti cakupan, analisis, hash, siklus, unresolved, simpul, import dan export. Semuanya harus ditolak. Referensi yang sudah dipakai juga ditolak. Sebaliknya, perubahan ID administratif, waktu, metrik dan narasi saja tidak boleh menimbulkan selisih fakta.

## Verifikasi lokal

- Windows 64-bit, Python 3.12.10 dan SQLite 3.49.1. Regresi penuh menjalankan 134 tes dalam 269,617 detik. Sebanyak 133 lulus dan satu tes symlink file dilewati karena izin Windows. Fixture Git nyata lulus.
- Linux x86-64, Python 3.12.15 dan SQLite 3.46.1. Regresi penuh menjalankan 134 tes dalam 354,967 detik. Sebanyak 133 lulus dan satu tes Git nyata dilewati karena Git tidak terpasang di image. Symlink file nyata lulus. Seluruh sembilan tes P3.4 lulus pada kedua platform. Setiap pasangan dibandingkan pada platform yang sama.
- Sembilan tes P3.4 lulus dalam 46,707 detik pada uji terarah Windows. Pembuatan tabel pertama selesai dalam 75,695 detik dan pemeriksaan ulang tabel akhir dalam 71,020 detik. Setiap putaran menjalankan 31 pasang operasi pada root sintetis baru. Durasi pengujian mencakup proses baru, validasi dan pembersihan fixture.
- [Kontrol isolasi](check_isolation.py) memakai pengganti CLI dalam proses terpisah agar dapat menyimulasikan pelanggaran. Pada percobaan awal kedua akses berhasil ditahan, tetapi pembersihan direktori sementara gagal dengan WinError 145. Pemeriksaan berikutnya menunjukkan subdirektori sudah kosong. Pembersihan sekarang mengulang secara terbatas khusus untuk kesalahan tersebut. Tiga pengulangan berturut-turut lulus tanpa menyisakan folder.
- Validasi paket Skill Creator lulus menggunakan PyYAML 6.0.3 sementara.

Pemeriksa P0.2 dan P0.4 lulus untuk delapan blok JSON, empat hash, lima run, sepuluh kasus negatif, 26 pasangan dokumen dan enam kontrol negatif. Seluruh 26 kasus penerimaan produk tetap NOT_RUN. Pemeriksa P2.2–P2.4, tiga lane P3.1, uji 64 modul P3.2 dan linimasa P3.3 juga lulus. Contoh diff S001 → S003 tetap identik setelah sumber tiket dipindahkan ke fixture bersama. Jev tidak dapat dikonsultasikan karena kredensial OpenRouter tidak tersedia. Tidak ada model pengganti.

## Reproduksi

Gunakan PowerShell dari root pengembangan dengan [lingkungan parser P2.1](../P2.1/RESULTS.md). Pemeriksa utama menolak tes yang dilewati bila parser TS/TSX belum tersedia. Perintah pertama mencocokkan tabel hasil yang ada. Opsi `--save-example` hanya untuk pembuatan pertama dan tidak menimpa berkas lama.

```powershell
undefined
.venv\Scripts\python.exe -I -B tests/test_equivalence.py -v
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
```

Untuk regresi Linux x86-64, siapkan image Python 3.12 slim lokal dan unduh wheel terpin. Container berjalan tanpa jaringan. Folder skill, tes dan wheel dipasang hanya baca. Lingkungan Python, salinan tes serta proyek sintetis berada di tmpfs. Suite memuat tes P3.4 tanpa membutuhkan folder dokumentasi.

```powershell
python -B -s -m pip --disable-pip-version-check download --no-cache-dir --only-binary=:all: --platform manylinux2014_x86_64 --platform manylinux_2_28_x86_64 --platform manylinux_2_17_x86_64 --python-version 312 --implementation cp --abi cp312 --abi abi3 -d .p34-probe/linux -r skills/read-codebase/scripts/requirements-structural.txt
docker run --rm --pull=never --network none --read-only --cap-drop ALL --security-opt no-new-privileges --user 65534:65534 --tmpfs /tmp:rw,exec,nosuid,size=96m --mount "type=bind,source=$PWD\skills,target=/src/skills,readonly" --mount "type=bind,source=$PWD\tests,target=/src/tests,readonly" --mount "type=bind,source=$PWD\.p34-probe\linux,target=/wheels,readonly" python:3.12-slim python -I -B -c "import shutil,os,unittest,sys,subprocess;import sqlite3;print(sys.version,sqlite3.sqlite_version,flush=True);subprocess.run(['python','-m','venv','--without-pip','/tmp/env'],check=True);subprocess.run(['python','-m','pip','--python','/tmp/env','--disable-pip-version-check','install','--no-compile','--no-cache-dir','--no-index','--find-links','/wheels','-r','/src/skills/read-codebase/scripts/requirements-structural.txt'],check=True);shutil.copytree('/src','/tmp/test');os.chdir('/tmp/test');subprocess.run(['/tmp/env/bin/python','-I','-B','-c','import tree_sitter,tree_sitter_typescript'],check=True);os.execv('/tmp/env/bin/python',['/tmp/env/bin/python','-B','-m','unittest','discover','-s','tests','-v'])"
```

## Batas dan tahap selanjutnya

Kedua jalur memakai parser dan resolver yang sama. Kesalahan ekstraksi bersama masih mungkin lolos meski hasilnya identik. Angka tes ini tidak menilai kecepatan repositori besar. Tidak ada klaim kesetaraan perilaku runtime, kontrak API atau alur lintas layanan. P3.5 tetap perlu memeriksa ketahanan saat gangguan, akses ditolak, ruang habis, perubahan branch, cache rusak dan persaingan penulis. Fase P3 tetap berjalan.
