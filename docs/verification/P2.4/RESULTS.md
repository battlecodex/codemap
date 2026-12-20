# P2.4 · Evaluasi interoperabilitas graph dan penutupan P2

19 Desember 2026 · [Kontrak](../../contracts.md) · [Roadmap](../../../ROADMAP.md) · [Perbandingan per relasi](../../../research/interop/P2.4/example/comparison.json)

**Evaluasi selesai. Impor ke snapshot ditunda.** Untuk lima file sintetis yang sama, semua 11 relasi internal punya pasangan di ekspor pembanding berarah. Ekspor ini tidak menyertakan hash byte setiap sumber atau ikatan ke snapshot lokal. Nama dan baris yang kebetulan cocok juga bisa berasal dari versi kode yang berbeda. Tidak ada relasi eksternal masuk ke SQLite, tidak ada perintah import baru, dan core tetap mandiri.

## Apa yang dibandingkan

[Generator](../../../research/interop/P2.4/generate.py) menulis ulang persis lima sumber UTF-8 contoh tiket [S001 P2.3](../P2.3/example/graph.json) di direktori sementara. Seluruh input buatan proyek ini. Dua proses terisolasi menghasilkan objek JSON identik untuk setiap mode. Masing-masing menjalankan ekstraksi AST lokal dari wheel resmi [pembanding 0.9.131](../../../research/interop/P2.4/requirements-probe.txt), membangun graph dengan build_from_json dan mengekspor dengan to_json tanpa pengelompokan komunitas. Tidak ada model, CLI instalasi host, pemindaian proyek privat atau akses jaringan selama ekstraksi. Jev tidak tersedia karena kredensial OpenRouter tidak ditemukan.

| Sampel | Simpul | Relasi | Cocok dengan acuan lokal | Ditahan |
|---|---:|---:|---:|---:|
| [Core S001](../P2.3/example/graph.json) | 10 | 11 | 11 | 0 |
| Pembanding bawaan, directed false | 10 | 14 | 0 | 14 |
| Pembanding berarah, directed true | 10 | 14 | 11 | 3 |

Default di sini mengacu ke pemanggilan API build_from_json tanpa opsi directed. Hasil ini tidak menggeneralisasi semua jalur CLI. Kedua keluaran mencatat graph.schema_version 1 dan versi produsen 0.9.131. Peringatan pada web/api.ts menyebut nol simbol. File tersebut hanya meneruskan export dan masih terlihat sebagai modul beserta relasinya.

| Pembanding berarah | Jumlah | Hasil pembandingan |
|---|---:|---|
| contains | 5 | Lima deklarasi pada modul dan posisi yang sesuai |
| calls | 3 | Dua panggilan Python dan satu TSX. Semua memiliki bukti panggilan lokal pada baris yang sama |
| imports | 2 | Dua import ke simbol akhir |
| re_exports | 2 | Satu ke simbol loadTickets cocok. Satu lagi dari web/api.ts ke modul web/client.ts tetap UNKNOWN |
| imports_from | 2 | routes.py ke store.py dan Board.tsx ke api.ts berbentuk relasi antarmodul. Core menyimpan module_id langsung pada binding. Keduanya tidak dihitung lagi sebagai import simbol |

Tiga relasi tambahan menunjukkan perbedaan representasi. Tidak ada klaim bahwa pembanding salah atau bahwa cakupan ini berlaku untuk repositori lain.

## Batas kepercayaan

[Probe](../../../research/interop/P2.4/probe.py) khusus fixture ini. Inputnya dua contoh tetap dan referensi S001. Tidak ada parameter untuk membuka path dari graph atau memuat plugin. Nilai artifact_digest adalah SHA-256 atas JSON eksternal kanonik. graph_hash mengacu ke objek graph lokal. Project dan snapshot pada laporan menunjuk pembanding lokal saja.

- Cocokkan versi skema dan produsen, arah, asal AST, jenis file, path relatif yang diizinkan, lokasi, label dan ID unik. Jangan pakai ID eksternal sebagai ID lokal. Tolak referensi putus, path di luar acuan, lokasi tidak valid, observasi bertentangan serta fitur yang belum diuji seperti multigraph dan hyperedges.
- Cocokkan endpoint, arah, jenis relasi serta posisi bukti. Panggilan wajib memiliki role call pada baris yang sama. Tahan duplikat, relasi tanpa arah atau relasi yang tidak punya padanan. Modul dan simbol tetap terpisah.
- Semua 14 link asli pada masing-masing ekspor berlabel EXTRACTED. Pengujian INFERRED menggunakan mutasi sintetis terpisah. Laporan mempertahankan confidence dan skor penerbit. Kandidat cocok diberi external_status INFERRED. Status lokal tetap milik core. Tidak ada label yang dinaikkan menjadi RUNTIME_VERIFIED.
- Keputusan DEFER adalah batas eksperimen tetap. Probe tidak bisa menerbitkan graph. Tinjau kembali bila ada pengikat tepercaya ke hash sumber tiap file, kecocokan skema dan arah, identitas tanpa ambiguitas, pemetaan jenis edge serta pemisahan asal bukti. Uji ulang bila versi produsen berbeda. Commit saja tidak cukup untuk file lokal yang telah berubah.

## Uji dan masalah yang ditemukan

| Uji | Hasil |
|---|---|
| [Kontrol kompatibilitas](../../../research/interop/P2.4/test_probe.py) | 11 dari 11 lulus dalam 0,072 detik |
| [Acuan struktural P2](../../../research/interop/P2.4/check_core.py) | Dua read dengan core mandiri. Lima file sama dengan S001. Semua 10 ID dan 11 relasi tepat, tanpa tambahan atau referensi putus. Setelah baris kosong ditambahkan, tiga lokasi panggilan maju satu baris |
| Windows AMD64, Python 3.12.10 | 87 dari 88 lulus dalam 132,198 detik. Symlink dilewati karena izin. Git nyata lulus |
| Linux x86_64, Python 3.12.15 | 87 dari 88 lulus dalam 215,273 detik. Git nyata dilewati karena Git tidak tersedia. Symlink lulus |
| Skill Creator | quick_validate.py lulus dengan PyYAML 6.0.3 sementara |
| P0.2, P0.4, P2.2 dan P2.3 | Pemeriksaan kontrak, penerimaan dokumen, siklus dan ekspor dijalankan ulang. Ke-26 kasus penerimaan produk tetap NOT_RUN |

Tes pertama untuk baris yang salah menyisakan lokasi lama pada also_seen. Probe menolak kontradiksi tersebut sebelum mencapai pembandingan baris. Tes kini mengubah kedua lokasi bersama. Skenario konflik tetap diuji terpisah. Pengujian P2 mencakup struktur dan pemanggilan langsung. Relasi HTTP, database, otorisasi dan verifikasi runtime mengikuti fase berikutnya.

## Menjalankan ulang

Saat [P9.1](../P9.1/RESULTS.md), pemeriksa acuan menambahkan ekspektasi khusus empat koleksi lapisan P5 dan satu bukti komponen TSX. Data asli S001 tetap sama. Skrip dan artefak riset dipindahkan ke direktori terpisah.

Dari root pengembangan, gunakan [lingkungan core P2.1](../P2.1/RESULTS.md). Tiga perintah pertama untuk pembandingan eksternal memakai contoh tersimpan dan pustaka standar.

```powershell
python -I -B research/interop/P2.4/test_probe.py -v
python -I -B research/interop/P2.4/probe.py
python -I -B docs/verification/P2.3/check_graph.py
.venv\Scripts\python.exe -I -B research/interop/P2.4/check_core.py
.venv\Scripts\python.exe -B -m unittest discover -s tests -v
python -I -B docs/verification/P2.2/check_cycles.py
python -B docs/verification/P0.2/check_examples.py
python -B docs/verification/P0.4/check_acceptance.py
```

Regresi Linux core terpisah, hanya dengan dua wheel parser internal dan mount baca saja.

```powershell
python -B -s -m pip --disable-pip-version-check download --no-cache-dir --only-binary=:all: --platform manylinux2014_x86_64 --platform manylinux_2_28_x86_64 --platform manylinux_2_17_x86_64 --python-version 312 --implementation cp --abi cp312 --abi abi3 -d .p24-probe/linux -r skills/read-codebase/scripts/requirements-structural.txt
docker run --rm --pull=never --network none --read-only --cap-drop ALL --security-opt no-new-privileges --user 65534:65534 --tmpfs /tmp:rw,exec,nosuid,size=96m --mount "type=bind,source=$PWD\skills,target=/src/skills,readonly" --mount "type=bind,source=$PWD\tests,target=/src/tests,readonly" --mount "type=bind,source=$PWD\.p24-probe\linux,target=/wheels,readonly" python:3.12-slim python -I -B -c "import shutil,os,unittest,sys,subprocess;print(sys.version,flush=True);subprocess.run(['python','-m','venv','--without-pip','/tmp/env'],check=True);subprocess.run(['python','-m','pip','--python','/tmp/env','--disable-pip-version-check','install','--no-compile','--no-cache-dir','--no-index','--find-links','/wheels','-r','/src/skills/read-codebase/scripts/requirements-structural.txt'],check=True);shutil.copytree('/src','/tmp/test');os.chdir('/tmp/test');subprocess.run(['/tmp/env/bin/python','-I','-B','-c','import tree_sitter,tree_sitter_typescript'],check=True);os.execv('/tmp/env/bin/python',['/tmp/env/bin/python','-B','-m','unittest','discover','-s','tests','-v'])"
```

### Reproduksi eksperimen opsional

Skrip dan data asli disimpan secara terpisah di [direktori riset](../../../research/interop/P2.4). Pertahankan metadata dan identitas penerbit dalam data asli. [Daftar wheel dan hash](../../../research/interop/P2.4/requirements-probe.txt) mencatat asal distribusi serta catatan lisensi. Gunakan lingkungan terpisah untuk eksperimen AST karena versi Tree-sitter berbeda dari core. Dependensi riset tidak dikirim dalam ZIP skill.

Mulai dari folder wheel kosong. Unduh dengan hash terkunci sebelum menjalankan container tanpa jaringan.

```powershell
python -B -s -m pip --disable-pip-version-check download --no-cache-dir --only-binary=:all: --platform manylinux2014_x86_64 --platform manylinux_2_28_x86_64 --platform manylinux_2_17_x86_64 --python-version 312 --implementation cp --abi cp312 --abi abi3 --no-deps --require-hashes -d .p24-probe/external -r research/interop/P2.4/requirements-probe.txt
docker run --rm --pull=never --network none --read-only --cap-drop ALL --security-opt no-new-privileges --user 65534:65534 --tmpfs /tmp:rw,exec,nosuid,size=384m --env HOME=/tmp --env OPENBLAS_NUM_THREADS=1 --mount "type=bind,source=$PWD\.p24-probe\external,target=/wheels,readonly" --mount "type=bind,source=$PWD\research\interop\P2.4\generate.py,target=/generate.py,readonly" python:3.12-slim python -I -B -c "import os,glob,subprocess;subprocess.run(['python','-I','-B','-m','pip','--disable-pip-version-check','install','--no-index','--no-cache-dir','--no-compile','--no-deps','--quiet','--target','/tmp/packages',*glob.glob('/wheels/*.whl')],check=True);os.environ['PYTHONPATH']='/tmp/packages';os.execvp('python',['python','-P','-s','-B','/generate.py'])"
```

Generator mencetak dua baris DEFAULT= dan DIRECTED= yang berisi JSON. Bandingkan objek setelah parsing dengan kedua file contoh. Tidak perlu menimpa contoh. Tidak ada wheel, kode pembanding atau lingkungan uji dalam paket skill.
