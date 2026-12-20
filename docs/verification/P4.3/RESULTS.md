# P4.3 · Perbandingan visual dua snapshot

19 Desember 2026 · [Roadmap](../../../ROADMAP.md) · [Kontrak](../../contracts.md) · [Buka S001 dan S003](example/graph.html) · [Buka contoh cakupan berbeda](example/limited.html)

**P4.3 selesai untuk pasangan eksplisit.** Laporan HTML berisi dua graph tersimpan dan ringkasan perubahannya. Tidak ada pemindaian proyek atau pengambilan versi lain saat laporan dibuka. Contoh publik memakai [fixture tiket sintetis](../../../tests/ticket_fixture.py). Proyek contoh privat tidak diakses.

![Dua versi dengan tiga modul baru dan satu modul berubah](compare.png)

## Cara memakai

Pilih dua ID struktural berbeda dari history. Ganti placeholder dengan root proyek dan lokasi penyimpanan eksternal yang sama dengan read sebelumnya. Flag ekspor terpisah dari teks permintaan.

```powershell
.venv\Scripts\python.exe -I -B skills/read-codebase/scripts/read_codebase.py --root "<project-dir>" --output "<data-dir>" --request "/read-codebase diff S001 S003" --save-viewer
```

Buka `<data-dir>/<project-id>/reports/S001-S003/graph.html` secara lokal. Perhatikan `data.viewer` pada keluaran JSON. Bila file itu sudah ada, perintah mengembalikan EXPORT_EXISTS dan mempertahankan isinya. Simpan HTML secara privat karena memuat kedua graph beserta nama, path, lokasi bukti dan perubahan file.

1. Tekan **S001** untuk membuka lima modul dengan tiga panah. Pilih **S003** untuk melihat delapan modul dengan lima panah. Simpul yang sama tetap di koordinat yang sama pada fixture ini.
2. Tekan **Compare** untuk melihat gabungan kedua versi. Legenda menampilkan tiga modul tambahan, satu modul berubah dan nol modul terhapus. `service/routes.py` memiliki relasi baru ke `service/events.py` dan `service/policy.py`. Tidak ada panah baru menuju `worker/audit.py`. Tanda tanya berarti referensi belum terselesaikan.
3. Pilih `routes.py`. Di panel bukti S003, buka `service/events.py` untuk memeriksa `emit_audit` di baris 12. Pilih bukti S001 di panel yang sama. Buka `service/store.py` untuk menemukan `fetch_rows` di baris 8. **Inspect** mempertahankan versi bukti saat menelusuri hubungan.
4. Tekan **⇄** untuk membalik arah. Tiga tambahan kini ditandai sebagai penghapusan. Pilih `policy.py` untuk membuka bukti S003. Tombol bukti S001 tidak aktif karena modul tersebut belum ada.
5. Buka **File changes** untuk melihat perubahan file secara terpisah, termasuk bila isi file berubah tanpa perubahan struktur. Dalam [contoh terbatas](example/limited.html), aturan ignore berbeda. Kedua versi dapat diperiksa sendiri, sedangkan perbandingan struktural dinonaktifkan dengan alasan SCOPE_CHANGED.

![Bukti versi S001 pada panel kanan](before.png)

![Pembalikan arah dengan bukti di sisi yang masih memiliki modul](reverse.png)

## Implementasi

[CLI](../../../skills/read-codebase/scripts/read_codebase.py) meneruskan permintaan ekspor ke [riwayat](../../../skills/read-codebase/scripts/history.py). Setelah validasi dua versi, [pembanding P3](../../../skills/read-codebase/scripts/comparison.py) memisahkan fakta struktural, file dan perubahan bukti. [Eksportir](../../../skills/read-codebase/scripts/viewer.py) mengelompokkan hasil berdasarkan modul dan pasangan terarah. Perubahan bukti saja tidak menghasilkan label Changed. Dua mode memakai [template](../../../skills/read-codebase/assets/viewer.html), [CSS](../../../skills/read-codebase/assets/viewer.css) dan [JavaScript](../../../skills/read-codebase/assets/viewer.js) bersama.

Posisi bersama menggunakan gabungan path kedua versi untuk tampilan tanpa filter dengan maksimal 80 modul. Pencarian, filter, perubahan ukuran layar dan graph yang lebih besar dapat mengatur ulang posisi. List mencakup seluruh hasil. Panel mengambil simbol dan bukti dari satu snapshot. Garis pada tampilan Compare bisa berasal dari versi yang berbeda. Jangan merangkainya menjadi jalur eksekusi. Pemilihan pasangan baru memerlukan ekspor baru.

## Bukti verifikasi

Windows, Python 3.12.10, Node 24.15.0, Playwright Core 1.56.1 dan Chrome 159.0.8154.108. Pengujian memakai fixture sintetis pada direktori sementara di root pengembangan. Contoh mengganti ID proyek yang berbasis lokasi menjadi P-tickets.

| Pemeriksaan | Hasil |
|---|---|
| [Tes CLI](../../../tests/test_timeline_viewer.py) | Sebelum implementasi, uji cakupan gagal dengan INVALID_ARGUMENT. Setelah implementasi 5/5 lulus dalam 10,835 detik. Meliputi urutan balik, sumber berubah, versi antara tidak diekspor, bukti saja, scope, rename, lintas branch, tanpa perubahan, input salah dan indeks rusak |
| Relasi yang berubah | Uji tambahan dengan import lalu panggilan baru pada pasangan ui.py → lib.py memberi status modified pada pasangan dan modul pemakai saja. Markdown memuat lokasi laporan yang benar |
| Regresi Windows | 165 tes dalam 218,741 detik, 164 lulus dan satu tes symlink dilewati karena izin Windows. Pemeriksaan kontrak P0.2, dokumen P0.4, linimasa P3.3 serta metadata skill lulus |
| [Pemeriksa contoh](check_example.py) | Contoh penuh dan terbatas cocok dengan ekspor baru. [Contoh P4.2](../P4.2/example/graph.html) diperbarui karena aset bersama. Data S003 dipastikan tetap identik. Replay contoh satu versi lulus |
| [Interaksi Chrome](check_ui.cjs) | Putaran akhir 11,951 detik. Dua arah, posisi, bukti, daftar file, pencarian, keyboard, filter, daftar mobile dan pembatasan cakupan lulus. Tidak ada permintaan eksternal atau kesalahan halaman pada pengujian offline |
| Koreksi | Tes P4.2 awalnya memilih semua dialog setelah dialog file ditambahkan. [Pemeriksa P4.2](../P4.2/check_ui.cjs) kini menargetkan dialog pintasan lewat nama aksesibel dan lulus. Uji penelusuran S001 awalnya kembali ke S003. Setelah perbaikan, penelusuran dan bukti panggilan tetap di S001. Kedua pengujian browser dijalankan ulang |

![Daftar modul dan legenda pada viewport 390 × 844](mobile.png)

## Reproduksi

Dari root pengembangan gunakan [lingkungan parser P2.1](../P2.1/RESULTS.md). Perintah npm hanya menyiapkan alat pengujian sementara dan memerlukan akses registry. Chrome lokal dibuka dengan konteks offline. Hilangkan `--capture` untuk mempertahankan tangkapan layar sebelumnya.

```powershell
.venv\Scripts\python.exe -I -B -m unittest discover -s tests -p test_timeline_viewer.py -v
.venv\Scripts\python.exe -I -B docs/verification/P4.3/check_example.py
.venv\Scripts\python.exe -I -B docs/verification/P4.2/check_example.py
.venv\Scripts\python.exe -B -m unittest discover -s tests -v
$env:npm_config_cache="$PWD\.p43-probe\npm-cache"
$env:npm_config_fetch_retries='1'
npm.cmd install --prefix .p43-probe --no-audit --no-fund --no-save --ignore-scripts playwright-core@1.56.1
node docs/verification/P4.2/check_ui.cjs .p43-probe/node_modules/playwright-core
node docs/verification/P4.3/check_ui.cjs .p43-probe/node_modules/playwright-core --capture
```

## Batas dan pekerjaan berikutnya

Pengujian sesi ini terbatas pada Windows dan Chrome. Mobile memakai simulasi ukuran layar. Belum ada uji lintas host, audit aksesibilitas penuh atau pengukuran penggunaan memori pada proyek besar. Jev tidak dapat dikonsultasikan karena kredensial OpenRouter tidak tersedia. Tidak ada model pengganti.

P4 masih berjalan. P4.4 akan menguji graph kosong, kecil, padat, label berbahaya dan ketepatan rujukan historis pada viewer satu dan dua versi.
