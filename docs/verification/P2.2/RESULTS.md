# P2.2 · Resolusi dependensi lokal

18 Desember 2026 · [Kontrak](../../contracts.md) · [Resolver](../../../skills/read-codebase/scripts/resolver.py) · [Lookup modul](../../../skills/read-codebase/scripts/module_paths.py) · [Tes](../../../tests/test_resolution.py)

**P2.2 selesai.** Profil structural memakai resolver local-1 untuk modul Python, TS dan TSX dari inventaris. Tidak ada dependency baru. Akses Jev melalui OpenRouter belum tersedia karena variabel kunci tidak ditemukan. Tidak ada penilaian Jev atau pergantian model.

## Demo dua snapshot

Buka [ringkasan S002](example/INDEX.md) dan [report.json](example/report.json). Keduanya diekspor oleh helper dari proyek tiket sintetis tanpa Git.

1. Pada S001, web/Board.tsx mengimpor loadTickets dengan alias load dari @ui/api. Pemetaan paths pada web/tsconfig.json mengarah ke web/api.ts yang meneruskan loadTickets dari web/client.ts. Satu import Python dari service/routes.py masih beralasan missing_module.
2. Tambahkan hanya service/policy.py dengan deklarasi visible dan import balik tickets dari routes.py. Read penuh kedua memakai --save-reports. File routes.py tidak berubah. S002 berinduk S001, satu file baru, nol berubah dan nol dihapus. Ketiga import serta satu re-export punya tujuan. Tidak ada unresolved dan ada satu kelompok siklus dua modul Python.
3. Status membaca S002. JSON ekspor sama dengan stdout. Kedua laporan tidak memuat marker privat atau path absolut fixture. Versi ini mencatat delapan file inventaris, lima file sumber diparse, sembilan simpul dan delapan edge. Metrik lintasan 218 ms pada mesin uji. Ini pemeriksaan H12 dengan read penuh. Pembaruan inkremental menunggu P3.

## Reproduksi

Gunakan [lingkungan P2.1](../P2.1/RESULTS.md) dengan tree-sitter 0.27.0 dan tree-sitter-typescript 0.23.2. Dari PowerShell di root pengembangan jalankan pengujian berikut. Tanpa wheel parser, tes TS dapat dilewati.

```powershell
.venv\Scripts\python.exe -B tests/test_resolution.py -v
.venv\Scripts\python.exe -B -m unittest discover -s tests -v
python -I -B docs/verification/P2.2/check_cycles.py
python -B docs/verification/P0.2/check_examples.py
python -B docs/verification/P0.4/check_acceptance.py
```

Uji Linux memakai image lokal tanpa jaringan dan mount hanya baca. Siapkan wheel sebelum menjalankan container.

```powershell
python -B -s -m pip --disable-pip-version-check download --no-cache-dir --only-binary=:all: --platform manylinux2014_x86_64 --platform manylinux_2_28_x86_64 --platform manylinux_2_17_x86_64 --python-version 312 --implementation cp --abi cp312 --abi abi3 -d .p22-probe/linux -r skills/read-codebase/scripts/requirements-structural.txt
docker run --rm --pull=never --network none --read-only --cap-drop ALL --security-opt no-new-privileges --user 65534:65534 --tmpfs /tmp:rw,exec,nosuid,size=96m --mount "type=bind,source=$PWD\skills,target=/src/skills,readonly" --mount "type=bind,source=$PWD\tests,target=/src/tests,readonly" --mount "type=bind,source=$PWD\.p22-probe\linux,target=/wheels,readonly" python:3.12-slim python -I -B -c "import shutil,os,unittest,sys,subprocess;print(sys.version,flush=True);subprocess.run(['python','-m','venv','--without-pip','/tmp/env'],check=True);subprocess.run(['python','-m','pip','--python','/tmp/env','--disable-pip-version-check','install','--no-compile','--no-cache-dir','--no-index','--find-links','/wheels','-r','/src/skills/read-codebase/scripts/requirements-structural.txt'],check=True);shutil.copytree('/src','/tmp/test');os.chdir('/tmp/test');subprocess.run(['/tmp/env/bin/python','-I','-B','-c','import tree_sitter,tree_sitter_typescript'],check=True);os.execv('/tmp/env/bin/python',['/tmp/env/bin/python','-B','-m','unittest','discover','-s','tests','-v'])"
```

| Pemeriksaan | Hasil aktual |
|---|---|
| Windows AMD64, Python 3.12.10 | Sebelas tes P2.2 lulus dalam 19,769 detik. Regresi 74 dari 75 lulus dalam 85,845 detik. Tes symlink dilewati karena izin. Git nyata lulus |
| Linux x86_64, Python 3.12.15 | 74 dari 75 lulus dalam 158,966 detik. Git nyata dilewati karena Git tidak tersedia. Symlink lulus |
| [Siklus](check_cycles.py) | 1.000 graph acak dengan seed 22 cocok dengan perhitungan keterjangkauan dua arah. Satu siklus 10.000 modul dikenali sebagai satu kelompok. Total 0,375 detik untuk algoritme saja |
| Skill Creator | quick_validate.py lulus dengan PyYAML 6.0.3 sementara |
| P0.2 dan P0.4 | Kontrak, hash, rangkaian versi, 26 pasangan penilaian dan kontrol negatif lulus pemeriksaan dokumen. Seluruh 26 kasus penerimaan produk masih NOT_RUN |

Dua read struktural dengan root skills/read-codebase/scripts menghasilkan graph identik dan summary unchanged. Hash semua 14 file tetap sama. Tiga belas file Python diparse. Dari 95 import, 34 ditautkan dan 61 belum terselesaikan. Tidak ada file proyek contoh privat yang dibutuhkan.

## Review

- Tes awal menemukan resolver masih none. Setelah implementasi, satu fixture paket menunjukkan false positive ambiguous_symbol saat initializer meneruskan submodul yang sama. Resolver kini mengikuti binding itu dengan bukti initializer. Kasus alias eksplisit dan import bertitik diuji terpisah.
- Uji mencakup import relatif, namespace, re-export lokal dan berantai, deklarasi bernama sama, TS index, perubahan konfigurasi, file diabaikan, ekspor privat, konflik wildcard, perubahan posisi baris, batas rantai 70 langkah, siklus tanpa target dan bukti gabungan tanpa edge ganda. Relasi import tidak menghasilkan calls.
- Target hasil lookup adalah inferensi lokal. Tidak ada evaluasi runtime, PYTHONPATH, plugin, perluasan tsconfig lewat extends, pencarian node_modules atau pemeriksaan tipe. Alias dinamis dan kandidat yang bersaing dapat tetap UNKNOWN. Siklus menggambarkan ketergantungan statis termasuk import tipe.
- P2.3 dapat memakai graph yang tersimpan untuk kueri simbol, tetangga, jalur terbatas dan ekspor. Data pemanggil memerlukan bukti lokasi panggilan terpisah.
