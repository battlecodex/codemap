# Mulai memakai read-codebase

Dibuat oleh [@BattleCodex](https://github.com/BattleCodex) · [README](../README.md) · [Pemasangan per host](host-adapters.md) · [Status pengujian](../ROADMAP.md)

## Coba tanpa akun AI

Dari direktori pengembangan skill, gunakan Python 3.12 dengan SQLite. Perintah ini hanya membuat proyek toko sintetis dan riwayatnya di direktori sementara baru.

```sh
python -I -B examples/quickstart.py
```

Di Windows, gunakan `py -3.12` bila `python` mengarah ke versi lain. Buka alamat `file:///…/graph.html` dari baris terakhir secara lokal. Di S001 fungsi `checkout()` mengembalikan nilai awal. Di S002 muncul modul `pricing.py` dan pemanggilan `discount()`. Hubungan ini disimpulkan dari kode. Program toko tidak dijalankan.

Setiap pengulangan memakai folder baru. Untuk membersihkan demo, tutup viewer dan hapus hanya folder `read-codebase-demo-…` yang alamatnya tercetak di baris pertama.

## Pakai pada proyek pilihan

Letakkan checkout skill dan penyimpanan data di luar proyek yang dianalisis. Mulai dari root checkout skill. Contoh PowerShell berikut memakai virtualenv baru untuk TypeScript dan TSX. Jika `.venv` sudah ada, periksa versinya sebelum memakai kembali. Contoh Python murni bisa langsung memakai Python 3.12 tanpa instalasi parser tambahan. Untuk langkah berikutnya isi `$python` dengan path interpreter tersebut jika melewati pembuatan virtualenv.

```powershell
py -3.12 -m venv .venv
$python = (Resolve-Path -LiteralPath '.venv\Scripts\python.exe').Path
& $python -I -B -m pip install --only-binary=:all: -r skills/read-codebase/scripts/requirements-structural.txt
```

Ganti kedua lokasi berikut dengan path absolut milikmu. `$proyek` harus sudah ada. Pilih lokasi penyimpanan lokal tepercaya untuk `$data`. Jika hanya ingin melihat gambaran awal, berhenti setelah `quick`.

```powershell
$proyek = 'D:\contoh\toko'
$data = 'D:\indeks-lokal'
$cli = (Resolve-Path -LiteralPath 'skills/read-codebase/scripts/read_codebase.py').Path
$lokasi = @('--root', $proyek, '--output', $data)
& $python -I -B $cli @lokasi --request '/read-codebase quick' --format markdown
& $python -I -B $cli @lokasi --request '/read-codebase read' --profile structural --save-reports --format markdown
```

Setelah ada perubahan, gunakan lokasi yang sama. Lihat ID sebenarnya di `history` sebelum memilih dua versi untuk dibandingkan.

```powershell
& $python -I -B $cli @lokasi --request '/read-codebase update' --format markdown
& $python -I -B $cli @lokasi --request '/read-codebase history' --format markdown
& $python -I -B $cli @lokasi --request '/read-codebase diff S001 S002' --save-viewer --format markdown
```

Viewer perbandingan disimpan di `<data>/<project-id>/reports/S001-S002/graph.html`. Jika tidak ada browser, hilangkan `--save-viewer` untuk membaca diff dalam bentuk Markdown. Jika file viewer sudah ada, buka file itu. Ekspor tidak menimpa file lama.

## Lanjut dari agent lain

Gunakan direktori proyek yang sama, folder data yang sama, dan ID versi yang ingin diperiksa. Di Codex gunakan `$read-codebase`. Pada host yang mendukung pemanggilan slash, gunakan nama lengkap `/read-codebase`. Contoh permintaan berikut cocok untuk sesi baru setelah demo.

```text
/read-codebase history
/read-codebase index --at S002
/read-codebase graph callers "discount" --at S002
/read-codebase verify --at S002
```

Untuk membuka hasil demo, pilih subfolder `shop` sebagai root proyek dan `data` sebagai penyimpanan di bawah folder demo yang dicetak. Periksa versi dan hasil verifikasi sebelum memakai ringkasan lama. Bila agent tidak dapat menjalankan proses lokal, gunakan [CLI](../README.md#read-your-own-project). Ketersediaan di setiap aplikasi tercatat dalam [hasil uji klien](verification/P8.3/RESULTS.md).

## Kendala dan data pribadi

- **Graph kosong.** `read` biasa menyimpan inventaris. Gunakan `--profile structural` pada perintah CLI atau `deep` tanpa flag profil.
- **Hasil parsial.** Periksa diagnostik, termasuk parser, izin baca, file yang diabaikan dan batas ukuran. Periksa `status` sebelum mengulang operasi.
- **Proses terhenti.** Periksa `status`. Gunakan [prosedur pemulihan](../README.md#data-and-recovery) bila ada `RECOVERY_REQUIRED`. Jangan menghapus jurnal SQLite.
- **Ingin menghapus data.** Hentikan akses, cocokkan `data.project` dari JSON `status` dengan satu direktori proyek di bawah folder data, lalu cadangkan bila perlu. Hapus hanya direktori proyek tersebut melalui pengelola file. Semua snapshot cabang dan ekspor yang ada di dalamnya ikut hilang. Uninstall skill tetap mempertahankan data.
- **Melaporkan masalah.** Gunakan [template bug](../.github/ISSUE_TEMPLATE/bug_report.md) dengan contoh fiktif. Simpan kode, nama file asli, database, log, tangkapan layar dan kredensial secara privat.
