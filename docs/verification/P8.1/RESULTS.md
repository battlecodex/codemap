# P8.1 · Satu skill dan enam paket lokal

20 Desember 2026 · Windows 11 · Python 3.12.10 · P8.1 lulus pada tingkat paket.

Manifest halaman ini merekam build awal. Gunakan [manifest P9.3](../P9.3/manifest.json) untuk ZIP lokal terbaru.

[Petunjuk untuk enam host](../../host-adapters.md) · [Manifest acuan](manifest.json) · [Keluaran validasi](validation.txt) · [Regresi](regression.txt)

## Cakupan

[Sumber utama](../../../skills/read-codebase/SKILL.md) memuat alur inti dan tautan ke lima panduan. [Pembuat ZIP](../../../adapters/build_packages.py) memilih berkas runtime secara eksplisit dan menyisipkan instruksi per host serta [penerima stdin](../../../adapters/host_request.py). Paket Codex menambahkan metadata antarmuka. Paket OpenCode menyertakan [command](../../../adapters/opencode.md). Keenam ZIP lokal tersimpan di `dist/` yang diabaikan Git. Tidak ada instalasi ke profil pengguna atau akses ke proyek contoh privat dalam verifikasi ini.

| Pemeriksaan | Hasil |
|---|---|
| Skill Creator | `quick_validate.py` lulus pada sumber dan enam hasil ekstraksi. Metadata YAML, ukuran, referensi, lokasi helper dan kompilasi skrip diperiksa terpisah. |
| Isi dan integritas | Empat ZIP berisi 50 berkas, Codex dan OpenCode masing-masing 51. Enam SHA-256 cocok. Pembuatan ulang menghasilkan byte yang sama di lingkungan ini. Berkas tambahan di luar daftar tidak ikut. Referensi atau aset yang hilang menggagalkan build. |
| Pemanggilan | 18 pemeriksaan tanpa eksekusi untuk pemicu tanpa aksi, update dan pertanyaan Unicode. 30 permintaan ditolak untuk stdin kosong, dua alias pendek, UTF-8 rusak dan input terlalu panjang. Semua tanpa indeks baru. |
| Uji setelah ekstraksi | Masing-masing paket dijalankan dari lokasi terpisah dengan spasi dan Unicode. `quick` tidak membuat penyimpanan. `deep` membaca Python, TS dan TSX ke S001. `update` membuat S002 dengan mode `reuse` dan nol file diurai ulang. |
| Bukti hasil | `index`, `verify`, `diff`, pembuatan HTML offline dan ekspor JSON lulus. Hash graph identik di keenam paket. HTML diperiksa sebagai berkas. Interaksi browser tidak diuji ulang di fase ini. |
| Batas data | Isi file, daftar file dan waktu modifikasi fixture tetap sama. Penanda rahasia pada `.env` sintetis tidak muncul di stdout atau berkas data hasil analisis. |
| Regresi | 30 modul, 288 tes, 287 lulus dan satu dilewati. `test_file_symlink` memerlukan hak symlink file Windows yang tidak tersedia. Durasi 180,24 detik dengan tiga pekerja. |

[Tes paket](../../../tests/test_packages.py) mula-mula gagal saat modul pembuat paket belum ada. Keempat tes lulus setelah implementasi. [Pemeriksa paket](check_packages.py) membandingkan ZIP dengan hasil build sumber lokal tepercaya sebelum menjalankan helper. Hash hanya berlaku untuk byte sumber dan lingkungan kompresi yang sama, termasuk format akhir baris. Manifest tidak membuktikan asal distribusi.

## Reproduksi

Jalankan dari root pengembangan dengan Python yang menyediakan PyYAML (diuji dengan 6.0.3) untuk validator. Helper memakai interpreter terpisah di `.venv` dengan [dependensi parser](../../../skills/read-codebase/scripts/requirements-structural.txt). Sesuaikan lokasi validator dengan instalasi Skill Creator. Gunakan direktori tujuan baru. Jangan memakai opsi optimasi Python yang mematikan assertion.

```powershell
$validator = Join-Path $HOME '.codex/skills/.system/skill-creator/scripts/quick_validate.py'
$dest = Join-Path (Get-Location) ("dist-" + (New-Guid))
.venv\Scripts\python.exe -I -B adapters/build_packages.py --output $dest
.venv\Scripts\python.exe -I -B -m unittest discover -s tests -p test_packages.py -v
python -B docs/verification/P8.1/check_packages.py --validator $validator --python .venv\Scripts\python.exe --dist $dest
```

Untuk mengulangi regresi per modul secara berurutan gunakan perintah berikut. Waktu dapat berbeda dari pengujian paralel.

```powershell
Get-ChildItem -LiteralPath tests -Filter 'test_*.py' -File | ForEach-Object {
    .venv\Scripts\python.exe -I -B -m unittest discover -s tests -p $_.Name
    if ($LASTEXITCODE -ne 0) { throw $_.Name }
}
```

## Yang masih terbuka

P8.2 menguji instalasi, upgrade, konflik dan uninstall. P8.3 memerlukan bukti pemanggilan pada klien asli termasuk penggunaan riwayat bersama. P8.4 mencakup sistem operasi lain. Matriks kompatibilitas [roadmap](../../../ROADMAP.md) tetap terbuka. Jev tidak dapat dikonsultasikan karena kunci OpenRouter tidak tersedia. Tidak ada keputusan dari model pengganti.
