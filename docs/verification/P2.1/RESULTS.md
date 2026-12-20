# P2.1 · Ekstraksi struktural

18 Desember 2026 · [Kontrak](../../contracts.md) · [Tes](../../../tests/test_structural.py) · [Roadmap](../../../ROADMAP.md)

**P2.1 selesai.** Read dengan `--profile structural` menyimpan fakta sintaks Python, TypeScript dan TSX pada snapshot. Default inventory tetap memakai pustaka standar. Keputusan ini menjaga kompatibilitas profil P1. Pilihan parser mengikuti [P0.3](../../technology-selection.md). Jev tidak dapat dikonsultasikan karena kredensial OpenRouter tidak tersedia. Tidak ada model pengganti.

## Hasil yang dapat diperiksa

- [INDEX.md](example/INDEX.md) dan [report.json](example/report.json) dihasilkan dari dua read struktural di proyek tiket sintetis tanpa Git. S001 memiliki lima file inventaris. Board.tsx mengimpor loadTickets dari client.ts dengan alias load, routes.py mendeklarasikan tickets, package.json dan requirements.txt menyatakan stack.
- Tambahkan service/policy.py berisi fungsi visible dan ubah routes.py untuk mengimpornya. Read kedua dengan `--save-reports` menghasilkan S002, induk S001, satu file baru, satu berubah, nol dihapus. Dari enam file inventaris, empat diparse dan dua tetap di inventaris sebagai JSON dan Text. Metrik lintasan S002 adalah 265 ms pada mesin uji.
- Graph memuat empat modul, empat fungsi, empat edge declares, dua import, lima ekspor termasuk kandidat Python dan dua target belum terhubung. JSON ekspor identik dengan respons CLI. Status membaca S002. Marker privat sintetis dan path absolut fixture tidak muncul di kedua laporan. Ini demo ekstraksi, belum menjalankan skenario produk A/B/C.
- Dua read struktural terhadap paket skill itu sendiri menghasilkan graph sama, ringkasan unchanged dan hash seluruh 14 file tetap sama. Sebelas file Python diparse, Markdown, Text dan YAML terhitung terpisah. Ditemukan 434 simpul, 423 edge dan 514 bukti. Hash setiap bukti cocok dengan file terkait.

## Menjalankan ulang di Windows

Gunakan PowerShell dari root pengembangan dengan Python 3.12. Buat virtualenv khusus skill bila belum ada. Paket disimpan di .venv lokal yang diabaikan Git. Jangan menginstal ke target analisis.

```powershell
python -B -s -m venv --without-pip .venv
python -B -s -m pip --python .venv --disable-pip-version-check install --no-compile --no-cache-dir --only-binary=:all: -r skills/read-codebase/scripts/requirements-structural.txt
.venv\Scripts\python.exe -B tests/test_structural.py -v
.venv\Scripts\python.exe -B -m unittest discover -s tests -v
python -B docs/verification/P0.2/check_examples.py
python -B docs/verification/P0.4/check_acceptance.py
```

Untuk mencoba profil, gunakan [contoh PowerShell pada kontrak](../../contracts.md). Bandingkan dua read dengan direktori output dan profil sama. Gunakan hanya proyek yang boleh dipindai. Perintah read membuat snapshot bahkan bila file identik.

## Linux terisolasi

Image Python lokal tanpa jaringan. Skill, tes dan wheel dipasang read-only. Salinan sementara, virtualenv dan fixture berada di tmpfs. Pada percobaan pertama argv pertama hanya `python` sehingga tiga tes TS dilewati. Ulangi dengan path interpreter lengkap dan periksa kedua impor sebelum suite.

```powershell
python -B -s -m pip --disable-pip-version-check download --no-cache-dir --only-binary=:all: --platform manylinux2014_x86_64 --platform manylinux_2_28_x86_64 --platform manylinux_2_17_x86_64 --python-version 312 --implementation cp --abi cp312 --abi abi3 -d .p21-probe/linux -r skills/read-codebase/scripts/requirements-structural.txt
docker run --rm --pull=never --network none --read-only --cap-drop ALL --security-opt no-new-privileges --user 65534:65534 --tmpfs /tmp:rw,exec,nosuid,size=96m --mount "type=bind,source=$PWD\skills,target=/src/skills,readonly" --mount "type=bind,source=$PWD\tests,target=/src/tests,readonly" --mount "type=bind,source=$PWD\.p21-probe\linux,target=/wheels,readonly" python:3.12-slim python -I -B -c "import shutil,os,unittest,sys,subprocess;print(sys.version,flush=True);subprocess.run(['python','-m','venv','--without-pip','/tmp/env'],check=True);subprocess.run(['python','-m','pip','--python','/tmp/env','--disable-pip-version-check','install','--no-compile','--no-cache-dir','--no-index','--find-links','/wheels','-r','/src/skills/read-codebase/scripts/requirements-structural.txt'],check=True);shutil.copytree('/src','/tmp/test');os.chdir('/tmp/test');subprocess.run(['/tmp/env/bin/python','-I','-B','-c','import tree_sitter,tree_sitter_typescript'],check=True);os.execv('/tmp/env/bin/python',['/tmp/env/bin/python','-B','-m','unittest','discover','-s','tests','-v'])"
```

## Verifikasi

| Lingkungan | Hasil |
|---|---|
| Windows AMD64, Python 3.12.10 | Sepuluh tes P2.1 lulus dalam 7,867 detik. Regresi 63 dari 64 lulus dalam 64,755 detik. Symlink file dilewati karena izin. Git nyata lulus |
| Linux x86_64, Python 3.12.15 | 63 dari 64 lulus dalam 71,660 detik. Sepuluh tes P2.1 dan symlink lulus. Git nyata dilewati karena Git tidak tersedia |
| Skill Creator | quick_validate.py lulus dengan PyYAML 6.0.3 sementara |
| Pemeriksaan P0.2 dan P0.4 | Delapan blok JSON, empat hash, lima run, sepuluh negatif, rantai A/B/C/C, 26 pasangan dan enam kontrol negatif lulus. Seluruh 26 skenario produk tetap NOT_RUN |

Tes memakai direktori sementara, termasuk path berspasi dan Unicode. Sebelum implementasi CLI menolak flag baru dengan INVALID_ARGUMENT. Setelah implementasi tes memeriksa BOM dan CRLF, posisi multiline, scope bertingkat, dua kelas bernama sama, ID setelah baris kosong, alias, re-export, tipe, import dinamis, ekspor Python, ignore, redaksi dan integritas objek SQLite. Tes tanpa site-packages memeriksa P1, Python, status dan kegagalan TS tanpa binding. Kesalahan sintaks dan parser hilang menghasilkan exit 2, tanpa graph sukses baru dan tanpa mengganti versi aktif.

## Batas dan tindak lanjut

- Parser memakai kembali teks dari lintasan verifikasi. File tetap dibaca dua kali untuk membandingkan inventaris. Graph dan JSON masih dibangun dalam memori. Biaya untuk repo besar belum diukur.
- Cakupan meliputi deklarasi umum. Nama dinamis, mutasi namespace, ekspor kondisional dan sintaks khusus dapat terlewat. Tree-sitter dapat menerima TSX yang ditolak compiler. Hasil ini tidak membuktikan kompilasi atau runtime.
- Nama simbol, specifier dan path dapat bersifat sensitif. Simpan laporan proyek nyata secara privat. Artefak di sini hanya dari fixture sintetis.
- P2.2 menangani resolusi lintas file. Query graph dan ekspor terpisah menunggu P2.3. Belum ada integrasi graph eksternal, update inkremental, adaptasi host atau publikasi GitHub.
