# P4.4 · Uji viewer historis offline

19 Desember 2026 · **Lulus untuk cakupan P4** · [Roadmap](../../../ROADMAP.md) · [Kontrak](../../contracts.md)

## Coba sendiri

Unduh atau buka [laporan tiket dua versi](../P4.3/example/graph.html) sebagai file lokal di Chrome. Pilih S001. Ada 5 modul dan 3 hubungan antarmodul. Pilih S003. Ada 8 modul dan 5 hubungan. Cari `emit_audit`. Panel Evidence menunjukkan `service/events.py`, S003, baris 2. Modul ini belum ada di S001. Cocokkan hasilnya dengan [tabel S001](../P4.1/example/S001.md) dan [tabel S003](../P4.1/example/S003.md).

![Modul baru beserta bukti S003](new-module.png)

## Temuan dan perbaikan

1. Saat nama file sama, pencarian `prior` yang hanya cocok di S001 semula membuka bukti S002. Beralih ke List juga mengganti pilihan manual S001. Sekarang panel memilih sisi yang cocok dan menjaga pilihan yang masih berlaku saat berganti tampilan. Pemilih snapshot utama tetap bisa mengganti versi.
2. Pada viewport 1360 × 820, pratinjau awal 80 dari 97 modul memadatkan 882 panah menjadi garis tipis di skala 4%. Tampilan baru memusatkan `m00.py` dengan enam tetangga di skala 115% pada halaman pertama. Skala bergantung pada ukuran layar. Buka Show overview untuk melihat hubungan lain di pratinjau atau List untuk menjangkau seluruh modul.
3. Label panjang bisa dibaca penuh di daftar dan panel bukti. Lihat [template](../../../skills/read-codebase/assets/viewer.html), [gaya](../../../skills/read-codebase/assets/viewer.css) dan [logika tampilan](../../../skills/read-codebase/assets/viewer.js).

| Sebelum perbaikan | Setelah perbaikan |
|---|---|
| [![Graph awal pada 4%](dense-before.png)](dense-before.png) | [![Tetangga langsung pada 115%](dense.png)](dense.png) |

## Skenario dan hasil

[Pembuat fixture](build_cases.py) menyiapkan empat proyek Python deterministik di direktori sementara dalam root skill. Setiap proyek menghasilkan satu HTML S001 dan satu pembanding S001 ke S002. [Tes browser](check_ui.cjs) membuka kedelapan file dan contoh tiket S001 ke S003 melalui `file:`. Chrome menggunakan konteks offline. Tidak teramati permintaan eksternal, popup, dialog asing, WebSocket, error konsol atau error halaman.

| Skenario | Harapan dan hasil pemeriksaan |
|---|---|
| [Kosong](empty.png) | Tidak ada kartu, panah, bukti atau kontrol zoom aktif. Daftar kosong. Pemilih versi dan Swap tetap berfungsi. Dialog file melaporkan tidak ada perubahan. |
| [File berubah](historical.png) | Tiga file per versi, lima path pada gabungan. Cari `prior` pada `app.py` untuk melihat S001 baris 2. Pindah ke List lalu Graph. Versi tetap S001. Cari `current` untuk melihat S002 baris 5. Tombol bukti juga mempertahankan pilihan manual. |
| [File dipindah atau dihapus](deleted.png) | Ikuti panggilan `moved` dari S001 ke `old.py`. Pada S002 relasi menuju `new.py`. Perubahan nama diberi label inferensi dan arah berbalik saat Swap. `gone.py` tetap memuat bukti `retired` S001 baris 2. |
| [Padat](dense.png) | 96 lalu 97 modul bernomor, masing-masing mengimpor 12 modul berikutnya secara melingkar. Seluruh halaman tetangga `m00.py` sesuai dengan graph tertanam tanpa duplikasi atau kartu bertumpuk. Ada 24 tetangga pada S001 dan 25 pada gabungan. Overview memuat 80 modul. List memuat semua 96 atau 97 dan dapat memilih modul terakhir untuk kembali ke Graph. |
| [Label berbahaya](labels.png) | Unicode, tanda penutup script, tag gambar, sintaks tautan dan teks panjang tampil sebagai teks. Pencarian dan dialog file tetap berfungsi. Tidak ada elemen gambar atau tautan aktif. Daftar pada viewport 390 × 844 tidak melebar keluar layar. Windows melarang sebagian karakter dalam nama file sehingga label ini disisipkan di memori sebelum serialisasi. |

Sesudah S002, pembuat fixture menimpa semua path sintetis dengan penanda berbeda, termasuk path yang sudah hilang. Tidak ada penanda pada HTML. Untuk skenario selain label, hash bukti diperiksa terhadap isi asli pada setiap versi. Ekspor hanya menambah laporan HTML pada penyimpanan uji. Graph tertanam dicocokkan dengan snapshot. Panel menampilkan koordinat historis tanpa membuka file kerja.

## Reproduksi dari root skill

Windows, PowerShell, Python 3.12.10 dengan [lingkungan P2.1](../P2.1/RESULTS.md), Node 24.15.0, Chrome 159.0.8154.108 headless. Instalasi alat uji sementara membutuhkan akses paket. Viewer yang diekspor dapat dibuka tanpa Node, server atau jaringan. Gunakan direktori `.p44-probe` khusus uji. Opsi `--capture` memperbarui screenshot hasil akhir. Screenshot sebelum perbaikan diarsipkan terpisah.

```powershell
$env:npm_config_cache="$PWD\.p44-probe\npm-cache"
npm.cmd install --prefix .p44-probe --no-audit --no-fund --no-save --ignore-scripts playwright-core@1.56.1 mermaid@13.0.0
.venv\Scripts\python.exe -I -B docs/verification/P4.4/build_cases.py
node docs/verification/P4.4/check_ui.cjs .p44-probe/node_modules/playwright-core --capture
.venv\Scripts\python.exe -I -B docs/verification/P4.1/check_diagrams.py --mermaid .p44-probe/node_modules/mermaid/dist/index.js
.venv\Scripts\python.exe -I -B docs/verification/P4.2/check_example.py
.venv\Scripts\python.exe -I -B docs/verification/P4.3/check_example.py
node docs/verification/P4.2/check_ui.cjs .p44-probe/node_modules/playwright-core
node docs/verification/P4.3/check_ui.cjs .p44-probe/node_modules/playwright-core
.venv\Scripts\python.exe -I -B -m unittest discover -s tests -p test_architecture.py -v
.venv\Scripts\python.exe -B -m unittest discover -s tests -v
python -B docs/verification/P0.2/check_examples.py
python -B docs/verification/P0.4/check_acceptance.py
.venv\Scripts\python.exe -I -B docs/verification/P3.3/check_timeline.py
```

- Uji browser P4.4 lulus dalam 28,77 detik termasuk pembuatan screenshot, di luar pembuatan fixture. HTML padat tunggal sekitar 1,70 MB dan pembanding sekitar 3,37 MB.
- P4.1 lulus pada enam render SVG Mermaid, termasuk pemeriksaan simpul dan label berarah. Sembilan tes arsitektur lulus, termasuk kesetaraan diagram dan tabel. Replay tiket memberi 14 bukti pada S001 dan 23 pada S003.
- Ketiga contoh HTML [tunggal](../P4.2/example/graph.html), [pasangan](../P4.3/example/graph.html) dan [cakupan terbatas](../P4.3/example/limited.html) diperbarui dan cocok dengan ekspor CLI setelah normalisasi ID proyek. Kedua rangkaian uji Chrome P4.2 dan P4.3 lulus.
- Regresi Python 288,733 detik untuk 165 tes. Sebanyak 164 lulus dan `test_file_symlink` dilewati karena izin symlink Windows tidak tersedia. Validasi skill, contoh P0.2, pemetaan dokumen P0.4 dan timeline P3.3 lulus. Pemeriksaan P0.4 tidak menjalankan 26 kasus penerimaan produk.

## Batas

Panah masih bisa bertumpuk di Overview. Fokus tetangga menampilkan hubungan langsung ke pusat pada halaman aktif. Uji ini belum mengukur batas memori atau kinerja proyek besar. Browser yang diuji hanya Chrome, tanpa integrasi keenam host. Semua data sintetis. Akses Jev melalui OpenRouter tidak tersedia pada sesi ini. [Handoff](../../../HANDOFF.md) melanjutkan ke P5.1.
