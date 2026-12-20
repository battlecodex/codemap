# P3.1 · Publikasi dan pemulihan snapshot

19 Desember 2026 · [Kontrak](../../contracts.md) · [Roadmap](../../../ROADMAP.md) · [Tes interupsi](../../../tests/test_recovery.py)

**P3.1 selesai untuk penyimpanan lokal.** Saat proses terputus sebelum commit S002, seluruh isi tabel kembali ke keadaan S001. Bila proses mati sesudah commit tetapi sebelum jawaban terkirim, S002 tetap aktif. Cek `status` sebelum memutuskan untuk membaca ulang. Setiap `read` yang berhasil tetap membuat versi baru.

## Apa yang berubah

[Penyimpanan](../../../skills/read-codebase/scripts/snapshot_store.py) mempertahankan ID run, urutan snapshot lintas lane, parent, objek SHA-256 dan format v1 dari P1.3. Satu transaksi SQLite menampung seluruh perubahan calon versi. Pemeriksaan struktur graph dipakai bersama oleh publikasi dan [kueri graph](../../../skills/read-codebase/scripts/graph_query.py). Header baru mengikat isi run sukses dengan checksum tambahan. Header lama tetap dapat dibaca. Hash membantu mendeteksi inkonsistensi lokal dan tidak menjamin keaslian data dari pihak lain.

[Baseline](../../../skills/read-codebase/scripts/baseline.py) memesan penulis sebelum pemindaian, memeriksa pointer terhadap run terakhir dan mencatat kegagalan secara terpisah bila memungkinkan. Skema kosong disimpan dahulu hanya untuk indeks baru. [CLI](../../../skills/read-codebase/scripts/read_codebase.py) menyediakan `--recover` terpisah. Gunakan root dan lokasi indeks eksternal yang sama. Contoh penggunaan tersedia di [panduan skill](../../../skills/read-codebase/SKILL.md).

## Bukti dan diagnosis

| Skenario | Hasil yang diperiksa |
|---|---|
| Dua penulis dan proyek lain | Saat capture berjalan, CLI kedua mendapat BUSY sebelum memiliki run. Status masih menunjukkan S001. Indeks proyek lain dapat ditulis |
| Pembaca saat staging | Setelah pointer sementara diubah ke S002 dalam transaksi, proses lain mengekspor graph S001 utuh |
| Pembaca menahan commit | Publikasi mencapai penulisan pointer, lalu BUSY dan RUN_NOT_SAVED. Isi empat tabel tidak berubah. Sesudah pembaca selesai, percobaan berikutnya menjadi S002 |
| H08, proses mati sebelum commit | Worker berhenti tanpa menutup SQLite. Pada publikasi pertama indeks tetap kosong dan percobaan berikutnya mendapat S001. Pada publikasi kedua seluruh tabel sama seperti sebelum interupsi. Read selanjutnya menerbitkan S002 dengan parent S001 |
| Jurnal yang memerlukan rollback | Status hanya baca melaporkan RECOVERY_REQUIRED, jurnal tetap ada. Pemulihan dua kali berturut-turut tidak menambah run atau versi. Dalam uji terpisah, read berikutnya memulihkan indeks lalu menerbitkan S002, dua run dan tiga objek untuk dua versi identik |
| Proses mati setelah commit | Worker berhenti sebelum menjawab. Status masih menemukan S002 sukses. Ekspor laporan berlangsung terpisah dari publikasi |
| Integritas dan kompatibilitas | Relasi tanpa simpul tujuan ditolak meski hash cocok. Parent run atau metrik yang diubah, pointer hilang dan hardlink jurnal ditolak. Header v1 tanpa checksum run tetap dapat dibaca dan dijadikan parent |
| Lane sintetis | S001 dan S003 berada pada main, S002 berada pada other. Setelah file sumber dihapus, pemulihan menemukan dua lane terbit dan tiga header. Lane kosong tidak mewarisi pointer |

Dua tes awal gagal pada implementasi lama karena proses kedua dapat ikut memindai dan relasi yang putus dapat diterbitkan. Uji pembaca kemudian mengungkap bahwa commit transaksi kosong pada indeks yang sudah ada bisa meminta kunci eksklusif terlalu dini. Reproduksi dengan dua koneksi mengisolasi penyebab itu. Setelah perbaikan, tes memastikan fungsi pemindah pointer benar-benar dipanggil sebelum konflik commit.

Untuk memaksa kondisi jurnal yang memerlukan rollback, hanya worker tes yang mengaktifkan `cache_spill` dan cache tiga halaman **sebelum** transaksi uji, menulis 40 objek sementara masing-masing 16 KiB dan memanggil `os._exit`. Percobaan mengubah pengaturan di tengah transaksi sebelumnya tidak menghasilkan kondisi ini. Tes memeriksa header jurnal, kegagalan pembaca hanya baca dan hilangnya baris sementara setelah rollback. Tidak ada opsi simulasi crash pada produk.

## Hasil akhir

Tes terarah Windows lulus 16 dari 16 dalam 16,823 detik. [Uji lane](check_lanes.py) lulus untuk main, other dan empty.

Review kompatibilitas menemukan validasi header sempat mengembalikan INDEX_CORRUPT untuk skema yang lebih baru. Tes tambahan mereproduksi masalah itu. Setelah koreksi, status, graph dan pemulihan mengembalikan UNSUPPORTED_SCHEMA sebelum menafsirkan isi skema baru dan database tetap sama.

| Lingkungan | Cakupan | Hasil |
|---|---|---|
| Windows Python 3.12.10, SQLite 3.49.1 | Regresi lengkap sesudah koreksi skema | 103 lulus dari 104 dalam 147,148 detik. Symlink file nyata dilewati karena izin Windows. Fixture Git nyata lulus |
| Linux Python 3.12.15, SQLite 3.46.1 | Regresi sebelum tambahan tes skema | 102 lulus dari 103 dalam 300,545 detik. Git tidak terpasang di image. Symlink nyata lulus |
| Linux Python 3.12.15, SQLite 3.46.1 | Pengujian ulang pemulihan sesudah koreksi skema | 16 dari 16 lulus dalam 42,466 detik. Suite penuh Linux tidak diulang sesudah koreksi ini |

Pemeriksa dokumen mencakup delapan blok JSON, empat hash, lima run, sepuluh kasus negatif, 26 pasangan penerimaan dan enam kontrol negatif. Semua 26 kasus penerimaan produk tetap NOT_RUN. Uji P2 mencakup 1.000 graph, siklus 10.000 modul, batas traversal 10.000 relasi, ekspor historis, 11 tes pembandingan lintas format serta 11 dari 11 relasi core. Validasi Skill Creator lulus dengan PyYAML 6.0.3 di direktori sementara. Jev tidak dapat dikonsultasikan karena kredensial OpenRouter tidak tersedia. Tidak memakai model pengganti.

## Reproduksi

Di PowerShell dari root pengembangan, gunakan [lingkungan parser P2.1](../P2.1/RESULTS.md). Semua fixture sementara berada di ruang kerja pengembangan atau dalam container. Tidak diperlukan proyek privat.

```powershell
.venv\Scripts\python.exe -B tests/test_recovery.py -v
.venv\Scripts\python.exe -B -m unittest discover -s tests -v
python -I -B docs/verification/P3.1/check_lanes.py
python -B docs/verification/P0.2/check_examples.py
python -B docs/verification/P0.4/check_acceptance.py
python -I -B docs/verification/P2.2/check_cycles.py
python -I -B docs/verification/P2.3/check_graph.py
python -I -B research/interop/P2.4/test_probe.py
.venv\Scripts\python.exe -I -B research/interop/P2.4/check_core.py
```

Untuk Linux x86-64, siapkan image Python 3.12 slim lokal dan unduh wheel terpin. Container berjalan tanpa jaringan. Hanya folder skill, tes dan wheel yang dipasang dengan akses baca. Salinan eksekusi dan lingkungan Python berada di tmpfs.

```powershell
python -B -s -m pip --disable-pip-version-check download --no-cache-dir --only-binary=:all: --platform manylinux2014_x86_64 --platform manylinux_2_28_x86_64 --platform manylinux_2_17_x86_64 --python-version 312 --implementation cp --abi cp312 --abi abi3 -d .p31-probe/linux -r skills/read-codebase/scripts/requirements-structural.txt
docker run --rm --pull=never --network none --read-only --cap-drop ALL --security-opt no-new-privileges --user 65534:65534 --tmpfs /tmp:rw,exec,nosuid,size=96m --mount "type=bind,source=$PWD\skills,target=/src/skills,readonly" --mount "type=bind,source=$PWD\tests,target=/src/tests,readonly" --mount "type=bind,source=$PWD\.p31-probe\linux,target=/wheels,readonly" python:3.12-slim python -I -B -c "import shutil,os,unittest,sys,subprocess;import sqlite3;print(sys.version,sqlite3.sqlite_version,flush=True);subprocess.run(['python','-m','venv','--without-pip','/tmp/env'],check=True);subprocess.run(['python','-m','pip','--python','/tmp/env','--disable-pip-version-check','install','--no-compile','--no-cache-dir','--no-index','--find-links','/wheels','-r','/src/skills/read-codebase/scripts/requirements-structural.txt'],check=True);shutil.copytree('/src','/tmp/test');os.chdir('/tmp/test');subprocess.run(['/tmp/env/bin/python','-I','-B','-c','import tree_sitter,tree_sitter_typescript'],check=True);os.execv('/tmp/env/bin/python',['/tmp/env/bin/python','-B','-m','unittest','discover','-s','tests','-v'])"
```

Untuk mengulang hanya tes pemulihan di Linux, ganti `'discover','-s','tests','-v'` pada perintah container dengan `'discover','-s','tests','-p','test_recovery.py','-v'`.

## Batas dan tindak lanjut

- Pemindaian yang lama menahan slot penulis per indeks. `timeout=0` mengembalikan BUSY tanpa antrean otomatis. `cache_spill=OFF` menunda penulisan halaman kotor dan dapat menaikkan penggunaan memori. Durasi tes regresi tidak mengukur kapasitas repositori besar.
- `--recover` menjalankan pemeriksaan SQLite, memeriksa semua header dan run terkait serta memvalidasi objek aktif setiap lane. Objek historis lama diperiksa saat diakses. Tidak ada perbaikan otomatis untuk data rusak atau pemulihan teks sumber. Jangan hapus jurnal secara manual.
- Penghentian proses di sini belum menyimulasikan hilangnya daya atau disk penuh. P3.5 tetap diperlukan. P3.2 menangani perhitungan perubahan dan invalidasi. P3.3 menyambungkan update, history, show dan diff.
- Rujukan SQLite mencakup [transaksi IMMEDIATE](https://www.sqlite.org/lang_transaction.html), [penguncian dan rollback jurnal](https://www.sqlite.org/lockingv3.html), [cache_spill](https://www.sqlite.org/pragma.html#pragma_cache_spill) dan [SQLITE_READONLY_ROLLBACK](https://www.sqlite.org/rescode.html#readonly_rollback).
