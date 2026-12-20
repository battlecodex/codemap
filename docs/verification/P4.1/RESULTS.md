# P4.1 · Diagram sistem dan modul

19 Desember 2026 · [Roadmap](../../../ROADMAP.md) · [Kontrak](../../contracts.md) · [Contoh S001](example/S001.md) · [Contoh S003](example/S003.md)

**P4.1 selesai.** [CLI](../../../skills/read-codebase/scripts/read_codebase.py) membuka graph struktural melalui [pembaca indeks](../../../skills/read-codebase/scripts/graph_query.py). [Proyeksi](../../../skills/read-codebase/scripts/architecture.py) menghasilkan dua tampilan. [Laporan](../../../skills/read-codebase/scripts/reports.py) menampilkan diagram dan tabel dari baris yang sama. [Petunjuk skill](../../../skills/read-codebase/SKILL.md) menjelaskan cara memakai dan menafsirkan keduanya.

## Pemakaian

Gunakan root dan direktori data eksternal yang sama dengan read struktural. Ganti kedua placeholder dengan path lokal. Gunakan `--format markdown` sebagai argumen CLI terpisah. Tanpa flag tersebut, JSON menyertakan baris, kode Mermaid, tabel dan sampel bukti.

```powershell
.venv\Scripts\python.exe -I -B skills/read-codebase/scripts/read_codebase.py --root "<project-dir>" --output "<data-dir>" --request "/read-codebase architecture --at S001" --format markdown
```

Hapus `--at S001` untuk versi aktif di lane sekarang. Saat memilih S001 lintas branch, periksa lane pilihan dan lane aktif secara terpisah. Kueri tidak membuat snapshot. Bila renderer tidak tersedia, baca tabel di bawah setiap diagram. Pembuatan laporan hanya membutuhkan Python dan indeks yang sudah ada.

## Hasil pada proyek tiket sintetis

[Pemeriksa](check_diagrams.py) membuat A dengan read struktural, lalu update B dan C. Setelah S003 aktif, pemeriksa meminta kedua versi melalui CLI, membandingkan hasil dengan graph asli dan memeriksa isi serta waktu modifikasi file sebelum dan sesudah kueri. Pada contoh, hanya ID proyek berbasis lokasi sementara yang diganti menjadi `P-tickets`.

| Versi | Kelompok sistem | Modul | Panah antarmodul | Sampel bukti unik |
|---|---|---:|---:|---:|
| [S001](example/S001.md) | service, web | 5 | 3 | 14 |
| [S003](example/S003.md) | service, web, worker | 8 | 5 | 23 |

S003 menambah `service/policy.py`, `service/events.py` dan `worker/audit.py`. Dua panah baru berasal dari `service/routes.py` ke policy dan events. Panggilan ke `visible_rows` dan `emit_audit` ada pada baris 11 dan 12. Worker tetap terpisah. Tidak ada edge yang membuktikan pengiriman pesan broker atau lalu lintas HTTP dari web ke service. Untuk menguji panah antarfolder, pemeriksa menambah satu import dan pemanggilan lintas folder pada tahap sintetis terpisah sesudah membandingkan kedua contoh.

## Verifikasi

- Baseline P3.5 sebelum implementasi lulus 23/23 dalam 49,173 detik. Uji awal P4.1 tanpa indeks gagal dengan NOT_IMPLEMENTED. [Tes CLI lama](../../../tests/test_cli.py) kini memakai frontend sebagai contoh aksi yang belum tersedia. Tes P4.1 memeriksa NO_BASELINE dan keberhasilan eksekusi architecture secara terpisah.
- Windows, Python 3.12.10 dan SQLite 3.49.1. Regresi penuh menjalankan 155 tes dalam 193,020 detik. Sebanyak 154 lulus dan satu tes symlink dilewati karena keterbatasan izin Windows.
- Review contoh menemukan bukti panggilan tanpa nama yang memakai path sebagai label modul. Koreksi membedakan peran bukti dan mengutamakan lokasi panggilan di file asal. Pembanding awal mendeteksi perubahan referensi bukti FastAPI dan APIRouter. Sesudah memeriksa perubahan baris dan memperbarui contoh, kedua keluaran cocok kembali. [Sembilan tes fitur](../../../tests/test_architecture.py) lulus ulang di Windows dalam 21,768 detik serta Linux x86-64 Python 3.12.15 dan SQLite 3.46.1 dalam 37,925 detik. Linux hanya menjalankan tes P4.1.
- Node 24.15.0 dan Mermaid 13.0.0 dipakai sementara untuk verifikasi. Enam diagram lulus parse dan render SVG lokal dalam pemeriksaan 5,637 detik termasuk replay CLI. XML hasil render diperiksa terhadap ID, label simpul dan arah serta label setiap panah. Pemeriksa menolak elemen tautan, gambar, skrip dan foreignObject. Lihat [sintaks flowchart Mermaid](https://mermaid.js.org/syntax/flowchart.html) dan [API Mermaid](https://mermaid.js.org/config/usage.html). Paket uji tidak disertakan dalam distribusi skill.
- Validasi metadata skill lulus dengan PyYAML 6.0.3 sementara. Jev belum dapat dikonsultasikan karena kredensial OpenRouter tidak tersedia. Tidak ada model pengganti. Semua pengujian menggunakan sumber sintetis, tanpa akses ke proyek contoh privat.

| Pemeriksaan | Hasil |
|---|---|
| Versi lama | S001 tetap tersedia sesudah penghapusan sumber, perubahan isi, perpindahan branch dan aktivasi versi baru. Graph dan hash tetap sesuai. Indeks tetap utuh |
| Bukti | Lokasi panggilan dan sampel bukti cocok dengan snapshot. Arah re-export TS mengikuti target akhir. Panggilan dan import dipisahkan dalam hitungan |
| Tampilan teks | Simpul, arah, label dan hitungan pada Mermaid sama dengan isi tabel. Modul terisolasi tetap terlihat, siklus dua arah tetap memiliki dua panah |
| Pratinjau besar | Dari 32 modul dan 186 pasangan terarah, tampil 30 modul dan 60 pasangan. Batas dinyatakan eksplisit, kedua ujung setiap panah tersedia, urutan deterministik |
| Label tak tepercaya | Unicode tetap terbaca. Pemutus blok kode, tanda kurung siku, entitas dan direktif Mermaid tidak aktif |
| Batas dan kegagalan | Graph struktural kosong memberi keterangan tanpa diagram semu. Snapshot inventory, ID hilang dan graph rusak menghasilkan GRAPH_UNAVAILABLE, SNAPSHOT_NOT_FOUND dan INDEX_CORRUPT. Tidak ada fallback pemindaian |

## Reproduksi

Di root pengembangan, gunakan [lingkungan parser](../P2.1/RESULTS.md) dengan tree-sitter 0.27.0 dan tree-sitter-typescript 0.23.2. Tes TS memerlukan kedua paket. Angka antarperintah tumpang tindih.

```powershell
.venv\Scripts\python.exe -I -B docs/verification/P3.5/check_phase.py
.venv\Scripts\python.exe -I -B -m unittest discover -s tests -p test_architecture.py -v
.venv\Scripts\python.exe -B -m unittest discover -s tests -v
.venv\Scripts\python.exe -I -B docs/verification/P4.1/check_diagrams.py
```

Untuk memeriksa SVG gunakan Node dan paket uji sementara di luar skill. Instalasi awal memerlukan akses registry. Setelah paket tersedia, pemeriksa berjalan lokal. Tanpa `--mermaid` pemeriksa hanya membandingkan snapshot dan Markdown.

```powershell
$env:npm_config_cache="$PWD\.p41-probe\npm-cache"; $env:npm_config_fetch_retries='0';
npm.cmd install --prefix .p41-probe --ignore-scripts --no-audit --no-fund --no-save mermaid@13.0.0
.venv\Scripts\python.exe -I -B docs/verification/P4.1/check_diagrams.py --mermaid .p41-probe/node_modules/mermaid/dist/index.js
```

Uji Linux memakai image lokal Python 3.12 slim, pengguna non-root, mount hanya baca dan salinan kerja sementara tanpa jaringan.

```powershell
python -B -s -m pip --disable-pip-version-check download --no-cache-dir --only-binary=:all: --platform manylinux2014_x86_64 --platform manylinux_2_28_x86_64 --platform manylinux_2_17_x86_64 --python-version 312 --implementation cp --abi cp312 --abi abi3 -d .p41-probe/linux -r skills/read-codebase/scripts/requirements-structural.txt
docker run --rm --pull=never --network none --read-only --cap-drop ALL --security-opt no-new-privileges --user 65534:65534 --tmpfs /tmp:rw,exec,nosuid,size=96m --mount "type=bind,source=$PWD\skills,target=/src/skills,readonly" --mount "type=bind,source=$PWD\tests,target=/src/tests,readonly" --mount "type=bind,source=$PWD\.p41-probe\linux,target=/wheels,readonly" python:3.12-slim python -I -B -c "import shutil,os,unittest,sys,subprocess;import sqlite3;print(sys.version,sqlite3.sqlite_version,flush=True);subprocess.run(['python','-m','venv','--without-pip','/tmp/env'],check=True);subprocess.run(['python','-m','pip','--python','/tmp/env','--disable-pip-version-check','install','--no-compile','--no-cache-dir','--no-index','--find-links','/wheels','-r','/src/skills/read-codebase/scripts/requirements-structural.txt'],check=True);shutil.copytree('/src','/tmp/test');os.chdir('/tmp/test');subprocess.run(['/tmp/env/bin/python','-I','-B','-c','import tree_sitter,tree_sitter_typescript'],check=True);os.execv('/tmp/env/bin/python',['/tmp/env/bin/python','-B','-m','unittest','discover','-s','tests','-p','test_architecture.py','-v'])"
```

## Batas dan pekerjaan berikutnya

Folder tingkat pertama hanya proksi struktur sistem. ID tampilan berlaku lokal. Hubungan adalah inferensi statis dan sampel bukti dibatasi. Gunakan `graph export --at S001` untuk graph lengkap. Batas keluaran tidak membatasi pemuatan graph ke memori. P4.2 akan menyediakan viewer HTML offline. Pengujian UI browser, pemilih versi dan verifikasi visual lintas host belum dilakukan. P4 masih berjalan.
