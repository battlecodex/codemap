# P4.2 · Viewer HTML offline

19 Desember 2026 · [Roadmap](../../../ROADMAP.md) · [Kontrak](../../contracts.md) · [Contoh S003](example/graph.html)

**P4.2 selesai untuk satu snapshot struktural.** Buka [graph.html](example/graph.html) langsung di browser. File contoh berasal dari fixture tiket sintetis. Direktori pengembangan skill menjadi satu-satunya lokasi kerja. Proyek contoh privat tidak diakses.

![Graph desktop S003](desktop.png)

## Membuat laporan lokal

Gunakan root dan output yang sama dengan pembacaan struktural terdahulu. Ganti kedua placeholder dengan path lokal absolut.

```powershell
.venv\Scripts\python.exe -I -B skills/read-codebase/scripts/read_codebase.py --root "<project-dir>" --output "<data-dir>" --request "/read-codebase architecture --at S003" --save-viewer
```

Tanpa `--at S003`, kueri memilih versi aktif pada lane saat ini. `--save-viewer` merupakan flag CLI terpisah. Gabungkan `data.project` dan `data.viewer` di bawah direktori data eksternal. Buka `reports/S003/graph.html` dari direktori proyek tersebut. Bila file sudah ada, ekspor berhenti dengan EXPORT_EXISTS. Pertahankan laporan terdahulu. Tanpa flag ekspor ini, architecture tetap membaca indeks dan menghasilkan JSON atau Markdown seperti P4.1.

[Ekspor Python](../../../skills/read-codebase/scripts/viewer.py) menggabungkan [HTML](../../../skills/read-codebase/assets/viewer.html), [CSS](../../../skills/read-codebase/assets/viewer.css), [JavaScript](../../../skills/read-codebase/assets/viewer.js) dan graph lengkap. SVG dibuat langsung di browser. Tidak diperlukan server, CDN, pemasangan pustaka pada proyek target atau paket JavaScript saat pemakaian. Simpan folder assets dan scripts bersama dalam distribusi skill. HTML memuat data privat. Simpan secara lokal dan jangan membagikannya tanpa pemeriksaan.

## Menelusuri S003

1. Cari `routes.py` atau `list_tickets` dengan tombol `/`. Tekan Enter untuk fokus pada hasil terpilih dan Enter lagi untuk memilih modul. Tekan Esc untuk membersihkan pencarian dan filter.
2. Panel Evidence menunjukkan lokasi modul dan item terkait. Buka `service/events.py` di bagian Depends on untuk melihat bukti import dan lokasi panggilan `emit_audit` pada `service/routes.py` baris 12. Pilih Inspect untuk berpindah modul. Referensi tetap terikat ke S003.
3. Pilih Frontend untuk melihat `Board.tsx` dan `client.ts`. Filter memakai folder yang dikenali. Web, service dan worker pada fixture tidak dihubungkan oleh panah HTTP atau broker rekaan.
4. Gunakan roda mouse atau tombol plus dan minus untuk zoom. Geser kanvas atau gunakan tombol panah saat kanvas memiliki fokus. Tekan `0` untuk mengembalikan skala, `L` untuk daftar atau graph, dan `E` untuk panel bukti. Bantuan keyboard tersedia di samping pilihan tampilan.

![Panel bukti panggilan](evidence.png)

## Hasil pengujian

| Pemeriksaan | Hasil |
|---|---|
| [Ekspor](../../../tests/test_viewer.py) | 5/5 lulus dalam 6,399 detik. Uji awal gagal dengan INVALID_ARGUMENT sebelum flag tersedia. Versi akhir membedakan indeks kosong, inventory dan ID hilang. Opsi invalid ditolak. File lama dipertahankan |
| Riwayat | S001 dengan 34 modul tetap memiliki graph lengkap meski pratinjau P4.1 dibatasi 30. Setelah update dan perubahan sumber tidak valid, isi graph dan hash tetap sesuai S001. Sumber, indeks dan laporan sebelumnya tidak berubah |
| Data dan paket | Karakter pembuka tag di JSON di-escape. Uji label penutup script dipulihkan sebagai teks. Hash CSP cocok dengan isi JavaScript. Validasi metadata skill lulus setelah memakai Python dengan PyYAML dari instalasi pengguna |
| [Replay](check_example.py) | Read A lalu update B dan C. Ekspor S003 cocok dengan contoh setelah mengganti ID proyek berbasis lokasi dengan P-tickets. Pemeriksa Markdown P4.1 tetap cocok untuk S001 dan S003 |
| [Browser](check_ui.cjs) | Chrome 159.0.8154.108, Playwright Core 1.56.1 dan Node 24.15.0. Uji ulang 7,745 detik. Graph memiliki 8 modul dan 5 panah. Pencarian, filter, klik bukti, perpindahan modul, pan, zoom, fokus keyboard, dialog bantuan dan daftar lulus. Tidak ada request eksternal atau error halaman selama skenario offline |
| Regresi Windows | 160 tes dalam 221,208 detik. Sebanyak 159 lulus dan satu tes symlink dilewati karena keterbatasan izin Windows. Tes ekspor termasuk dalam jumlah ini. Tidak ada regresi Linux pada sesi P4.2. |

Tangkapan desktop berukuran 1360 × 820. Pada lebar 390 piksel, diagram awal mengecilkan teks sehingga daftar menjadi tampilan awal. Tombol Graph tetap tersedia. Pengujian mobile memakai viewport Chrome 390 × 844. Pengujian aksesibilitas terbatas pada kontrol dan interaksi keyboard. Belum dilakukan audit pembaca layar atau pengujian perangkat fisik.

![Tampilan daftar pada layar kecil](mobile.png)

## Reproduksi

Windows dengan Python 3.12.10 dan [parser P2.1](../P2.1/RESULTS.md). Jalankan dari root pengembangan. Paket Playwright hanya untuk pengujian. Perintah npm memerlukan jaringan saat menyiapkan alat. Pemeriksa memakai Chrome lokal dan mematikan jaringan halaman. Hilangkan `--capture` bila tidak ingin memperbarui screenshot.

```powershell
.venv\Scripts\python.exe -I -B -m unittest discover -s tests -p test_viewer.py -v
.venv\Scripts\python.exe -I -B docs/verification/P4.2/check_example.py
.venv\Scripts\python.exe -B -m unittest discover -s tests -v
$env:npm_config_cache="$PWD\.p42-probe\npm-cache"
$env:npm_config_fetch_retries='1'
npm.cmd install --prefix .p42-probe --no-audit --no-fund --no-save --ignore-scripts playwright-core@1.56.1
node docs/verification/P4.2/check_ui.cjs .p42-probe/node_modules/playwright-core --capture
```

## Batas dan langkah berikutnya

Kanvas menampilkan maksimal 80 modul dalam satu tampilan. Gunakan List dan pencarian untuk semua hasil. File tetap membawa graph penuh sehingga penggunaan memori mengikuti ukuran snapshot. Relasi statis, label lapisan dan tata letak tidak membuktikan alur runtime. Pengujian graph padat dan pemeriksaan visual lebih luas masuk P4.4. Tidak ada verifikasi browser selain Chrome dalam sesi ini. Jev tidak dapat dikonsultasikan karena kredensial OpenRouter tidak tersedia. Tidak ada keputusan Jev atau model pengganti.

P4.3 akan menambahkan pemilih versi, perbandingan dua snapshot dan legenda perubahan.
