# P9.2 · Dari daftar tiket ke audit akses

20 Desember 2026 · [@BattleCodex](https://github.com/BattleCodex) · [README](../../../README.md) · [Runner](../../../examples/tickets.py) · [Fixture](../../../tests/ticket_fixture.py)

**Apa yang berubah sejak versi pertama?** Handler `list_tickets` kini memanggil modul kebijakan akses dan modul audit. Di S003, `service/routes.py` baris 11 memanggil `visible_rows` dan baris 12 memanggil `emit_audit`. Worker memiliki deklarasi untuk topik yang sama. Pengiriman event belum terverifikasi.

![Graph A ke C dengan panel bukti terbuka pada pemanggilan emit_audit di baris 12](tickets.png)

## Jelajahi tiga versi

| Versi dan diagram | Perubahan yang bisa diperiksa | Modul | Panah antarmodul |
|---|---|---:|---:|
| [A · S001](../P4.1/example/S001.md) | Board memanggil klien HTTP. Handler mengambil tiket dan menyaringnya berdasarkan peran | 5 | 3 |
| [B · S002](S002.md) | Aturan pindah dari handler ke `service/policy.py`. [Diff A → B](S001-S002.md) | 6 | 4 |
| [C · S003](../P4.1/example/S003.md) | Tambahan `service/events.py` dan `worker/audit.py`. [Diff B → C](S002-S003.md) | 8 | 5 |

Buka [viewer A → C](../P4.3/example/graph.html) dari salinan lokal. Gunakan **S001**, **S003** lalu **Compare**. Pilih `routes.py` dan buka `service/events.py` di panel bukti. Alihkan bukti ke **S001** untuk melihat dependensi lama. [Diff A → C](S001-S003.md) mencatat tiga file baru dan satu berubah. Kedua langkah mengubah `routes.py`, jadi perubahan ini hanya muncul sekali pada perbandingan langsung. ID aktif S003 juga muncul saat membandingkan A dan B karena semua laporan dibuat setelah update terakhir.

Setiap panah menggabungkan hubungan impor dan panggilan pada pasangan modul yang sama. Diagram sistem mengelompokkan folder. Diagram modul dan tabel memuat bukti statis. [Alur Board](flow.md) menghubungkan kandidat `GET /tickets` ke handler dan menunjukkan kemungkinan konsumen `tickets.listed`. Kecocokan URL dan nama topik belum membuktikan routing HTTP, otorisasi atau penerimaan event. Aplikasi sintetis tidak dijalankan.

## Jalankan sendiri

Gunakan Python 3.12 dengan SQLite dalam lingkungan virtual aktif di root pengembangan. Langkah pertama memasang [parser yang dipatok](../../../skills/read-codebase/scripts/requirements-structural.txt) dan dapat dilewati jika versi yang sama sudah tersedia. Demo berjalan lokal tanpa layanan, token atau host AI.

```sh
python -I -B -m pip install --only-binary=:all: -r skills/read-codebase/scripts/requirements-structural.txt
python -I -B examples/tickets.py
```

Buka URI `graph.html` yang dicetak. Folder baru `P92-tickets-…` berisi proyek sintetis versi C di `tickets/`, riwayat di `data/`, tiga diagram arsitektur dalam Markdown, tiga diff, `flow.md`, dan `benchmark.json`. Di `data/<project-id>/reports/` terdapat viewer per pasangan, termasuk `S001-S002/graph.html` dan `S002-S003/graph.html`. Tutup viewer dan hapus hanya folder demo yang dicetak bila sudah selesai. Untuk contoh Python tanpa parser tambahan, gunakan [quickstart](../../quickstart.md).

## Benchmark yang bisa diulang

```sh
python -I -B examples/tickets.py --check --runs 5
```

Setiap putaran membuat proyek dan indeks kosong baru. Runner menulis hanya file fixture yang berubah sebelum setiap perintah. Urutannya `read --profile structural` lalu dua `update` yang mewarisi profil. Waktu dinding mencakup proses Python baru, eksekusi CLI dan pengambilan keluarannya. Pembuatan fixture, pemeriksaan hash, ekspor viewer dan laporan di luar pengukuran. Cache OS tidak dikosongkan. Mode `--check` mencetak JSON dan membersihkan folder sementara.

| Operasi | Diparse | Dari cache | Median Windows (ms) | Rentang (ms) |
|---|---:|---:|---:|---:|
| A · baca | 5 | 0 | 574,188 | 567,597–860,733 |
| B · update | 2 | 4 | 733,886 | 580,652–776,275 |
| C · update | 3 | 5 | 685,597 | 569,182–721,676 |

[Lima putaran Windows](windows.json) menunjukkan pemakaian ulang hasil parsing. Median kedua update di sini lebih lama dari baca awal. Ukuran dan isi tiap versi berbeda. Gunakan [benchmark P7.3](../P7.3/RESULTS.md) untuk biaya update satu file sampai skala 10.000 file. [Satu putaran Linux](linux.json) di Docker tanpa jaringan memeriksa portabilitas. Waktu antarmesin tidak dibandingkan.

## Verifikasi

- Windows 3.12.10 dan Linux 3.12.15 lulus. Runner memeriksa isi dan waktu perubahan file target sebelum dan sesudah setiap operasi CLI, rantai parent, hash manifest dan graph tiap versi, file berubah per pasangan serta hash diff A → C terhadap [acuan P8.4](../P8.4/expected.json). Laporan berulang harus identik setelah penggantian ID proyek berbasis lokasi dengan `P-tickets`.
- Pemeriksaan Linux pertama menemukan perbedaan profil di dua snapshot HTML. Saat membandingkan dengan contoh Windows, pemeriksa menyesuaikan versi patch Python dan `ignore_case` pada acuan sesuai platform. HTML keluaran tetap menyimpan metadata aslinya. Bagian lain harus sama. Pemeriksaan Windows diulang setelah koreksi.
- [Tes README](../P9.1/check_readme.py) lulus ulang di Windows. Runner menolak parser hilang dan `--runs 0` dengan kode keluar 2. Tidak ada perubahan runtime skill atau paket distribusi. P8.3, macOS dan regresi rilis P9.4 tetap terbuka.
- [Uji browser](check_ui.cjs) lulus dengan Node 24.15.0, Chrome 159.0.8154.108 headless dan jaringan halaman dimatikan. Screenshot 1440 × 900 menunjukkan baris bukti. Daftar 390 × 844 memuat delapan modul tanpa luapan horizontal. Keenam diagram Mermaid berhasil dirender ke SVG dengan jumlah panah sesuai tabel. Tidak ada permintaan luar atau error halaman yang teramati.

Untuk mengulang uji browser opsional, gunakan Chrome lokal dan alat uji berikut dalam direktori baru. `--capture` memperbarui screenshot. Hilangkan flag itu untuk verifikasi saja. Persiapan alat dapat membutuhkan jaringan.

```sh
npm install --prefix .p92-ui-probe --no-audit --no-fund --no-save --ignore-scripts playwright-core@1.62.1
npm pack --ignore-scripts --pack-destination .p92-ui-probe mermaid@11.16.1
tar -xf .p92-ui-probe/mermaid-11.16.1.tgz -C .p92-ui-probe package/dist/mermaid.min.js
node docs/verification/P9.2/check_ui.cjs .p92-ui-probe/node_modules/playwright-core .p92-ui-probe/package/dist/mermaid.min.js --capture
```

Pada mesin uji, instalasi lengkap dependensi transitif secara offline gagal karena cache tidak lengkap. Uji memakai Playwright Core dan berkas `mermaid.min.js` dari arsip npm lokal. Keduanya hanya untuk pengujian browser.
