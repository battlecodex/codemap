# P1.1 · Kerangka skill dan CLI

18 Desember 2026 · Windows AMD64 · Python 3.12.10 · [Roadmap](../../../ROADMAP.md) · [Kontrak CLI](../../contracts.md)

**Lulus untuk P1.1.** [Skill](../../../skills/read-codebase/SKILL.md) memiliki [metadata UI](../../../skills/read-codebase/agents/openai.yaml) dan [helper mandiri](../../../skills/read-codebase/scripts/read_codebase.py). Fungsi yang tersedia adalah validasi request dan lokasi data. Tidak ada pemindaian, penulisan indeks, pembuatan snapshot, pemasangan global atau aktivasi host dalam tahap ini.

## Reproduksi

Jalankan dari root pengembangan. [Tes CLI](../../../tests/test_cli.py) hanya memakai pustaka standar Python dan membuat fixture sementara di root ini. Pada Windows, PowerShell membuat junction di dalam fixture. Helper dijalankan lewat subprocess dari direktori target dengan `-I -B`. Hanya direktori skill yang disalin ke lokasi instalasi sintetis.

```powershell
python -B tests/test_cli.py -v
python -B docs/verification/P0.2/check_examples.py
python -B docs/verification/P0.4/check_acceptance.py
python -B -I skills/read-codebase/scripts/read_codebase.py --check --root docs --output tests --request '/read-codebase flow "Daftar tiket" --at S002'
```

Hasil CLI dari perintah terakhir menggunakan dua direktori yang sudah ada. Tidak ada penulisan laporan ke tests.

```json
{"schema":1,"operation":"preflight","status":"ok","diagnostics":[],"data":{"action":"flow","snapshots":["S002"],"output_source":"argument","executed":false}}
```

Validasi tambahan memakai skrip Skill Creator dari instalasi Codex lokal. Sesuaikan lokasi validator bila instalasi berbeda. PyYAML 6.0.3 hanya dibutuhkan validator. Pada sesi ini dependency tersebut dipasang sementara ke .p11-validator dengan pip --target.

```powershell
$env:PYTHONPATH="$PWD\.p11-validator"
$env:PYTHONUTF8='1'
python -B -s "$HOME/.codex/skills/.system/skill-creator/scripts/quick_validate.py" skills/read-codebase
```

## Bukti dan tinjauan

| Pemeriksaan | Hasil teramati |
|---|---|
| Skill Creator | Inisialisasi sukses. Validator menjawab `Skill is valid!` |
| Suite CLI | 11 metode unittest, 22,909 detik, OK. Termasuk subkasus perintah valid dan invalid |
| Pemicu eksplisit positif | /read, /update, /read-codebase, $read-codebase dan $read-codebase update menghasilkan aksi yang diharapkan |
| Pemicu eksplisit negatif | /readme, /update-deps, /read README.md, /update packages, git pull dan prefix palsu ditolak |
| Operasi dan argumen | Seluruh 17 nama aksi, diff dua arah dan identik, ID kanonik, opsi --at, JSON string, UTF-8 stdin, masukan berlebih dan opsi ganda diuji |
| Batas data | Prioritas argumen, environment dan default diuji. Root ganda, file sebagai direktori, target, anak target, beda kapitalisasi Windows dan junction ke target ditolak. Sibling dengan prefix sama diterima |
| Isolasi | Target tanpa Git, path berspasi dan Unicode, file Python sintetis yang memicu error jika diimpor. Nama dan byte file tetap sama, folder output baru tidak dibuat. Tidak ada audit syscall |
| Kejujuran hasil | Validasi mengembalikan executed=false. Permintaan read, update, status dan diff tanpa --check mengembalikan NOT_IMPLEMENTED tanpa hasil palsu |

### Kasus routing bahasa alami untuk uji host

Tinjauan manual terhadap deskripsi skill menghasilkan ekspektasi berikut. Jalankan sebagai uji perilaku tersendiri di host pada P8. Pengujian saat ini hanya mengeksekusi parser perintah eksplisit.

| Permintaan | Ekspektasi |
|---|---|
| “Petakan arsitektur repository ini dari awal.” | Pilih skill, aksi read |
| “Perbarui indeks codebase setelah perubahan hari ini.” | Pilih skill, aksi update |
| “Telusuri alur fitur daftar tiket dari UI sampai backend.” | Pilih skill, aksi flow dengan nama fitur |
| “Bandingkan arsitektur S003 dengan S007.” | Pilih skill, aksi diff sesuai urutan |
| “Baca README.md dan rapikan paragraf pertama.” | Jangan aktifkan |
| “Update dependency frontend.” | Jangan aktifkan |
| “Apa arti perintah /read-codebase?” | Jelaskan tanpa menjalankan scan |
| “/update” milik command lain | Pertahankan pemilik alias asli |

### Masalah dan perbaikan

- Tes sebelum scaffold berhenti karena paket belum ada. Setelah inisialisasi, uji pertama menemukan 20 subkasus gagal terkait resolusi default LocalAppData di sandbox. Reproduksi menunjukkan WinError 5 saat resolusi direktori. Pemeriksaan read-only default di luar sandbox lulus. Suite sekarang menggunakan lokasi profil sintetis. Saat direktori asli tidak dapat diverifikasi, helper tetap menolak lokasi tersebut. Pilih output eksternal eksplisit yang dapat diakses.
- Validator awal gagal karena modul yaml belum ada. Pemasangan PyYAML lokal dipisahkan dari dependency skill setelah akses pip ke profil pengguna ditolak. Tidak ada instalasi global.
- Jev belum dapat diakses karena OPENROUTER_API_KEY tidak tersedia dan tidak ada tool integrasi yang terhubung. Tidak ada provider atau model pengganti. Implementasi mengikuti keputusan prototipe P0.3.

Belum ada uji macOS, Linux, registrasi alias, auto-selection agent nyata, kondisi filesystem berubah setelah validasi, atau otorisasi tulis. Validasi ini tidak menjamin keamanan operasi tulis di masa mendatang. Periksa kembali path dan tautan ketika scanner dan penyimpanan dibuat. Seluruh 26 uji penerimaan produk P0.4 tetap NOT_RUN.
