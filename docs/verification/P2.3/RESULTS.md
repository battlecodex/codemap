# P2.3 · Kueri graph dan ekspor snapshot

18–19 Desember 2026 · [Kontrak](../../contracts.md) · [Implementasi](../../../skills/read-codebase/scripts/graph_query.py) · [Tes CLI](../../../tests/test_graph.py) · [Pemeriksa ekspor](check_graph.py)

**P2.3 selesai.** Kueri memakai objek graph pada snapshot terpilih. Pembaca membuka SQLite dalam mode baca saja. Hanya permintaan eksplisit `graph export` dengan opsi CLI `--save-graph` menulis file ekspor eksternal. Tes memakai fixture sintetis tanpa membuka proyek contoh privat. Jev tidak tersedia karena kredensial OpenRouter tidak ditemukan. Tidak ada model pengganti.

## Demo historis

- S001 memuat service/routes.py dan service/store.py beserta web/Board.tsx, web/api.ts dan web/client.ts. Python memakai alias fetch. TSX memanggil load lewat re-export TS. Ada 10 simpul, 11 edge dan 3 relasi calls dengan bukti. Tidak ada unresolved pada contoh ini.
- S002 mengganti routes.py dengan satu fungsi list_tickets tanpa panggilan ke penyimpanan. Kueri pemanggil fetch_rows pada versi aktif mengembalikan nol edge. Pemanggil loadTickets tetap Board.
- Permintaan `/read-codebase graph path "dashboard" "fetch_rows" --depth 3 --at S001` menghasilkan [jalur historis](example/path.md). Dua panggilan berasal dari routes.py baris 7 dan 4. Status setelah [ekspor S001](example/graph.json) tetap S002. Payload graph hasil ekspor cocok dengan hasil read S001.
- Pemeriksa mandiri menghitung ulang SHA-256 graph, memeriksa tiga lokasi pemanggilan terhadap acuan dan memeriksa batas 10.000 kunjungan edge. Data yang disimpan hanya berasal dari fixture. Jangan mempublikasikan ekspor privat tanpa pemeriksaan.

## Reproduksi lokal

Gunakan PowerShell di root pengembangan dengan [lingkungan P2.1](../P2.1/RESULTS.md). Paket struktural tree-sitter 0.27.0 dan tree-sitter-typescript 0.23.2 diperlukan untuk membuat graph TS/TSX. Kueri diuji dengan site-packages dinonaktifkan.

```powershell
.venv\Scripts\python.exe -B -m unittest discover -s tests -v
python -I -B docs/verification/P2.3/check_graph.py
python -I -B docs/verification/P2.2/check_cycles.py
python -B docs/verification/P0.2/check_examples.py
python -B docs/verification/P0.4/check_acceptance.py
```

Untuk mencoba CLI pada kode skill sendiri, gunakan lokasi eksternal yang belum dipakai atau pilih ID snapshot yang ada. Read membuat satu versi baru. Export ke stdout tidak menyimpan file.

```powershell
$cli = 'skills/read-codebase/scripts/read_codebase.py'
$base = @('-I', '-B', $cli, '--root', 'skills/read-codebase/scripts', '--output', '.example-data')
.venv\Scripts\python.exe @base --request '/read-codebase read' --profile structural --format markdown
.venv\Scripts\python.exe @base --request '/read-codebase graph search "shortest"' --format markdown
.venv\Scripts\python.exe @base --request '/read-codebase graph callers "shortest"' --format markdown
.venv\Scripts\python.exe @base --request '/read-codebase graph neighbors "graph_query.py::view"' --format markdown
.venv\Scripts\python.exe @base --request '/read-codebase graph path "graph_query.py::execute" "shortest" --depth 3' --format markdown
.venv\Scripts\python.exe @base --request '/read-codebase graph export'
```

Pengujian tambahan pada paket skill sendiri dengan root skills/read-codebase/scripts menemukan satu pemanggil shortest, 31 relasi tetangga view sebelum batas tampilan dan jalur execute → view → shortest. Keduanya merupakan edge calls berstatus INFERRED. Graph ekspor sama dengan hasil read. Hash seluruh 15 file tidak berubah.

## Regresi Linux

Container berjalan tanpa jaringan. Input dipasang hanya baca. Salinan skill, virtualenv dan fixture berada dalam tmpfs.

```powershell
python -B -s -m pip --disable-pip-version-check download --no-cache-dir --only-binary=:all: --platform manylinux2014_x86_64 --platform manylinux_2_28_x86_64 --platform manylinux_2_17_x86_64 --python-version 312 --implementation cp --abi cp312 --abi abi3 -d .p23-probe/linux -r skills/read-codebase/scripts/requirements-structural.txt
docker run --rm --pull=never --network none --read-only --cap-drop ALL --security-opt no-new-privileges --user 65534:65534 --tmpfs /tmp:rw,exec,nosuid,size=96m --mount "type=bind,source=$PWD\skills,target=/src/skills,readonly" --mount "type=bind,source=$PWD\tests,target=/src/tests,readonly" --mount "type=bind,source=$PWD\.p23-probe\linux,target=/wheels,readonly" python:3.12-slim python -I -B -c "import shutil,os,unittest,sys,subprocess;print(sys.version,flush=True);subprocess.run(['python','-m','venv','--without-pip','/tmp/env'],check=True);subprocess.run(['python','-m','pip','--python','/tmp/env','--disable-pip-version-check','install','--no-compile','--no-cache-dir','--no-index','--find-links','/wheels','-r','/src/skills/read-codebase/scripts/requirements-structural.txt'],check=True);shutil.copytree('/src','/tmp/test');os.chdir('/tmp/test');subprocess.run(['/tmp/env/bin/python','-I','-B','-c','import tree_sitter,tree_sitter_typescript'],check=True);os.execv('/tmp/env/bin/python',['/tmp/env/bin/python','-B','-m','unittest','discover','-s','tests','-v'])"
```

## Hasil verifikasi

| Pemeriksaan | Hasil |
|---|---|
| Windows AMD64, Python 3.12.10 | 87 dari 88 lulus dalam 126,935 detik. Symlink file dilewati karena izin. Repo Git nyata lulus |
| Linux x86_64, Python 3.12.15 | 87 dari 88 lulus dalam 215,928 detik. Git nyata dilewati karena Git tidak tersedia. Symlink lulus |
| Skill Creator | quick_validate.py lulus dengan PyYAML 6.0.3 sementara |
| check_graph.py | Hash, referensi, tiga lokasi panggilan dan batas 10.000 edge lulus |
| check_cycles.py | 1.000 graph acak dan satu siklus 10.000 modul lulus |
| P0.2 dan P0.4 | Delapan blok JSON, empat hash, lima run, sepuluh negatif, rantai A/B/C/C serta 26 pasangan penilaian lulus pemeriksaan dokumen. Kasus produk tetap NOT_RUN |

Semua 13 tes P2.3 lulus di kedua platform. Tes awal menerima NOT_IMPLEMENTED sebelum graph diaktifkan. Saat pengembangan, satu tes mencoba membaca diagnosis Markdown sebagai JSON. Tes diperbaiki agar memeriksa kode keluar dan teks INVALID_ARGUMENT. Verifikasi akhir diulang setelah sesi terputus.

## Batas yang perlu diketahui agent berikutnya

- Search, neighbors dan path bisa membaca graph P2.1 atau P2.2 sepanjang integritasnya valid. Callers membutuhkan profil dengan bukti panggilan. Snapshot inventaris tidak dapat menjawab kueri graph. Query tidak membuat snapshot pengganti.
- Panggilan langsung ke fungsi lokal, fungsi bernama yang diimpor, alias dan namespace sederhana ditautkan secara statis. Pemanggilan melalui callback anonim, objek dinamis atau dispatch metode dapat terlewat. Gunakan role call untuk membedakan lokasi pemanggilan dari bukti deklarasi dan import. Tidak ada eksekusi target.
- Traversal dibatasi dan menangani siklus. Setiap kueri masih memuat serta memvalidasi seluruh objek graph di memori. Durasi suite bukan benchmark repositori besar.
- Alias dan nama simbol dapat sensitif. Ekspor disimpan di folder versi baru dan ditolak jika folder itu sudah ada. File ekspor belum menjadi format pertukaran lintas alat. Evaluasi tersebut dijadwalkan pada P2.4.
