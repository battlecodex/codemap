# P3.3 · Update, history, show dan diff

19 Desember 2026 · [Kontrak](../../contracts.md) · [Roadmap](../../../ROADMAP.md) · [Contoh diff S001 → S003](example/diff.md)

**P3.3 selesai di CLI lokal.** Empat perintah versi tersedia melalui `--request`. Slot penulis, publikasi atomik, integritas objek dan pembatalan transaksi mengikuti P3.1. Mesin P3.2 menentukan pemakaian cache. Pengujian menggunakan proyek sintetis saja. Proyek contoh privat tidak diakses.

## Cara memakai

Gunakan Python 3.12 dan pilih root proyek serta direktori data eksternal terpisah. Contoh berikut mengasumsikan helper terpasang di bawah root pengembangan dan variabel `$target` serta `$data` sudah menunjuk dua direktori tersebut. Simpan lokasi yang sama sepanjang riwayat. Setelah dua pemindaian pertama pada lane dan indeks baru, S001 dan S002 dapat dibandingkan.

```powershell
$cli = "skills/read-codebase/scripts/read_codebase.py"
.venv\Scripts\python.exe -I -B $cli --root $target --output $data --request '/read-codebase read' --profile structural
.venv\Scripts\python.exe -I -B $cli --root $target --output $data --request '/read-codebase update'
.venv\Scripts\python.exe -I -B $cli --root $target --output $data --request '/read-codebase history' --format markdown
.venv\Scripts\python.exe -I -B $cli --root $target --output $data --request '/read-codebase show S001'
.venv\Scripts\python.exe -I -B $cli --root $target --output $data --request '/read-codebase diff S001 S002' --format markdown
```

`/update` dan `$read-codebase update` masuk ke operasi yang sama. Gunakan alias pendek hanya jika host mengarahkannya ke skill ini. Tanpa profil eksplisit, update mengambil profil lane aktif setelah kunci penulis didapat. Tanpa parent, update melakukan pembacaan penuh inventory dengan alasan NO_BASELINE. Pilih --profile structural sejak awal bila perlu graph. Untuk memaksa analisis ulang, gunakan read dengan profil yang diinginkan. --save-reports tersedia untuk read dan update.

## Pembuktian H01–H04

[Pemeriksa](check_timeline.py) membuat variasi tiket [A/B/C](../../fixtures.md) dengan frontend TS/TSX dan backend Python di folder berspasi. Hanya pembuat fixture yang mengubah input. Setiap pemanggilan CLI memeriksa kesamaan byte file sebelum dan sesudah. Kode contoh tidak dijalankan. Tidak ada server, permintaan HTTP atau broker aktif.

| Tahap | Perintah | Versi | Parent | File | Ekstraksi baru | Hasil |
|---|---|---|---|---:|---:|---|
| H01 · A | read structural | S001 | kosong | 5 | 5 | Full, baseline |
| H02 · B | update | S002 | S001 | 6 | 2 | Incremental, policy.py masuk dan routes.py berubah |
| H03 · C | read structural | S003 | S002 | 8 | 8 | Full, events.py dan worker/audit.py masuk, routes.py berubah |
| H04 · C | update | S004 | S003 | 8 | 0 | Reuse, ID baru dengan graph dan graph_hash identik |

History menunjukkan keempat versi. Show mengembalikan graph yang sama dengan hasil saat versi itu dibuat. S001 → S003 melaporkan empat file berubah, termasuk pemisahan kebijakan dan penambahan audit. S002 → S003 melaporkan tiga file dan hanya panggilan audit baru dari dua panggilan tersebut. S003 → S004 kosong untuk file, struktur, bukti serta kandidat dampak. Seluruh kueri mempertahankan S004 aktif.

Contoh Markdown direkam dari CLI. Hanya ID proyek yang diganti dengan label publik P-tickets. Versi akhir menampilkan nama simbol pada relasi dan nomor baris pada simpul. Rincian tautan deklarasi tetap tersedia dalam JSON. Untuk menghasilkan contoh pertama kali, pemeriksa dipanggil dengan `--save-example` yang membuat file secara eksklusif. Tanpa opsi ini, pemeriksa membandingkan keluaran dengan contoh tersimpan.

## Integritas dan interpretasi

- Dua pengujian awal atas P3.2 menghasilkan NOT_IMPLEMENTED untuk update dan history. [Sembilan tes CLI](../../../tests/test_history.py) sekarang mencakup permintaan pertama, penggunaan ulang, read paksa, ekspor, profil otomatis, riwayat kosong, versi hilang, data rusak, pembalikan arah, transaksi gagal, lane berbeda dan pembacaan versi lama sesudah penghapusan sumber.
- [History](../../../skills/read-codebase/scripts/history.py) memeriksa header, run, urutan parent dan pointer tanpa memuat seluruh graph. Ringkasan disimpan pada run sukses sejak P3.3. Versi lama memakai hash untuk menentukan label perubahan. Show dan diff memeriksa isi objek serta referensi graph yang dipilih melalui indeks hanya baca.
- [Pembanding](../../../skills/read-codebase/scripts/comparison.py) memakai dua ujung langsung. Perubahan yang dibatalkan tetap terlihat di history meski diff akhir kosong. Pergeseran bukti saja tidak menambah atau menghapus simpul. Path dampak mengikuti konsumen menuju dependensi dan selalu terikat ke satu ID snapshot. Maksimum 100 kandidat terdekat. Status INFERRED memerlukan verifikasi sebelum dianggap sebagai perubahan perilaku.
- Profil berbeda menghasilkan partial dengan alasan. Bila cakupan berubah, hanya modifikasi di path bersama yang bisa dinilai. Jika tidak ada irisan, perbandingan berhenti dengan INCOMPATIBLE_SNAPSHOT. Analisis kontrak aplikasi dan alur runtime belum tersedia sehingga keduanya bernilai null. Tidak ada klaim bahwa worker menerima event.
- Pada [laporan](../../../skills/read-codebase/scripts/reports.py), hitungan arsitektur merangkum simpul dan relasi statis. Keluaran Markdown membatasi daftar panjang. Gunakan JSON untuk menelusuri ID bukti dan rincian perubahan per sisi.

## Hasil verifikasi

- Regresi Windows 64-bit dengan Python 3.12.10 dan SQLite 3.49.1 menjalankan 125 tes dalam 275,842 detik. Sebanyak 124 lulus. Kasus symlink dilewati karena izin Windows. Fixture Git asli lulus.
- Regresi Linux x86-64 dengan Python 3.12.15 dan SQLite 3.46.1 menjalankan 125 tes dalam 461,774 detik. Sebanyak 124 lulus. Kasus Git asli dilewati karena Git tidak tersedia dalam image. Symlink asli lulus.
- Setelah penyempurnaan nama simbol dan baris di laporan, sembilan tes CLI versi diulang dan semuanya lulus di Windows dalam 58,556 detik dan Linux dalam 85,432 detik. Pemeriksa H01–H04 juga dijalankan ulang terhadap contoh Markdown akhir. Angka regresi penuh berasal dari rangkaian yang dimulai sebelum penyempurnaan tampilan tersebut.
- Pemeriksaan tambahan dengan header sintetis tanpa `run.comparison` memastikan history tetap dapat dibuka, update mewarisi structural dan kueri tidak mengubah byte indeks. Pada graph sintetis dengan 109 konsumen langsung, pembanding melaporkan batas 100 dari 109, memakai jalur tujuan untuk jarak sama dan mempertahankan referensi bukti.

- Pemeriksaan P0.2 dan P0.4 lulus untuk delapan blok JSON, empat hash, lima run, sepuluh kasus negatif, 26 pasangan dan enam kontrol negatif. Pengujian ini tidak mengubah status NOT_RUN untuk 26 kasus penerimaan produk.
- Pemeriksaan P2.2–P2.4 lulus untuk 1.000 graph, siklus 10.000 modul, batas traversal, ekspor historis, 11 tes pembandingan dan 11 dari 11 relasi core. Pemeriksa lane P3.1 dan uji 64 modul P3.2 lulus. Validasi Skill Creator lulus dengan PyYAML sementara. Tidak ada dependensi runtime baru.
- Jev tidak dapat dikonsultasikan karena kredensial OpenRouter tidak tersedia. Tidak ada model pengganti. Pemeriksaan di atas dilakukan secara lokal.

## Reproduksi

Gunakan PowerShell dari root pengembangan dengan [lingkungan parser P2.1](../P2.1/RESULTS.md).

```powershell
.venv\Scripts\python.exe -B tests/test_history.py -v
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

Untuk Linux x86-64 siapkan image Python 3.12 slim lokal dan unduh wheel terpin. Container tes berjalan tanpa jaringan dengan skill, tes dan wheel terpasang hanya baca. Salinan pengujian berada di tmpfs.

```powershell
python -B -s -m pip --disable-pip-version-check download --no-cache-dir --only-binary=:all: --platform manylinux2014_x86_64 --platform manylinux_2_28_x86_64 --platform manylinux_2_17_x86_64 --python-version 312 --implementation cp --abi cp312 --abi abi3 -d .p33-probe/linux -r skills/read-codebase/scripts/requirements-structural.txt
docker run --rm --pull=never --network none --read-only --cap-drop ALL --security-opt no-new-privileges --user 65534:65534 --tmpfs /tmp:rw,exec,nosuid,size=96m --mount "type=bind,source=$PWD\skills,target=/src/skills,readonly" --mount "type=bind,source=$PWD\tests,target=/src/tests,readonly" --mount "type=bind,source=$PWD\.p33-probe\linux,target=/wheels,readonly" python:3.12-slim python -I -B -c "import shutil,os,unittest,sys,subprocess;import sqlite3;print(sys.version,sqlite3.sqlite_version,flush=True);subprocess.run(['python','-m','venv','--without-pip','/tmp/env'],check=True);subprocess.run(['python','-m','pip','--python','/tmp/env','--disable-pip-version-check','install','--no-compile','--no-cache-dir','--no-index','--find-links','/wheels','-r','/src/skills/read-codebase/scripts/requirements-structural.txt'],check=True);shutil.copytree('/src','/tmp/test');os.chdir('/tmp/test');subprocess.run(['/tmp/env/bin/python','-I','-B','-c','import tree_sitter,tree_sitter_typescript'],check=True);os.execv('/tmp/env/bin/python',['/tmp/env/bin/python','-B','-m','unittest','discover','-s','tests','-v'])"
```

Untuk menjalankan ulang hanya sembilan tes versi di Linux, ganti `'discover','-s','tests','-v'` dengan `'discover','-s','tests','-p','test_history.py','-v'` pada perintah terakhir.

## Pekerjaan berikutnya

P3.4 membandingkan update dan read independen pada input identik dengan indeks pembanding kosong. P3.5 melengkapi skenario ketahanan. Uji H01–H04 di sini terbatas pada snapshot, file, graph statis dan riwayat. Validasi lintas lapisan dan integrasi enam host tetap terpisah.
