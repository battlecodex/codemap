# P5.5 · Laporan lintas lapisan

19 Desember 2026 · [Kontrak](../../contracts.md) · [Laporan S001](example/layers.md) · [ERD](example/erd.svg) · [Sequence](example/sequence.svg) · [Handoff](../../../HANDOFF.md)

## Hasil P5

**P5 selesai untuk analisis statis lokal.** [Fixture gabungan](../../../tests/layers_fixture.py) membentuk satu aplikasi sintetis sebelum pemindaian. Versi S001 memiliki 13 fakta frontend, 8 backend, 18 database, 9 event dan 80 bukti unik. Kueri `/read-codebase layers --at S001` tetap menghasilkan tabel dan diagram asal setelah berkas penyimpanan dihapus pada S002 dan handler dihapus dari direktori kerja. Setiap daftar fakta dalam laporan cocok dengan kueri lapisan terpisah pada S001. Hash serta waktu modifikasi input dan indeks tidak berubah selama kueri.

| Pertanyaan | Bukti di S001 |
|---|---|
| Apa pemicu dari UI? | Route `/tickets/[id]` merender TicketForm. `web/TicketForm.tsx` L5–9 menghubungkan onSubmit, submit dan save. `web/client.ts` L2–3 menyebut POST /tickets. Host dari environment dan rewrite tidak dapat dipastikan. |
| API mana yang relevan? | `desk/api.py` L7–11 mendaftarkan POST /tickets ke create pada app. Hanya satu registrasi sesuai method dan path. Hubungan antarproses tetap INFERRED. Skema body dan respons belum tersedia. |
| Apa cabang izinnya? | `desk/auth.py` L3–6 memuat dependency member. Cabang benar dari `user.role != "member"` melempar HTTP 403. Pemeriksaan ini tidak membuktikan izin aktual. |
| Data mana yang tersentuh? | Handler memanggil change pada L9. `desk/storage.py` L14–20 memuat transaksi, update dan add pada model Ticket, invalidasi cache serta rollback di cabang exception. Read di fungsi load tidak dihubungkan ke create. |
| Relasi apa yang dideklarasikan? | `desk/models.py` L5–10 mendeklarasikan `tickets.owner_id` yang merujuk `users.id`. ERD memakai panah FK agar tidak mengasumsikan kardinalitas atau keadaan database aktif. |
| Di mana bukti asinkron berakhir? | `desk/api.py` L10 memuat apply_async. `desk/tasks.py` L3–4 mendeklarasikan kandidat worker record. L11 di api.py menyebut nama task lain tanpa consumer yang terdeteksi. Pengiriman dan konsumsi tetap null. |

[Proyeksi](../../../skills/read-codebase/scripts/layers.py) membaca satu graph terverifikasi tanpa memperbarui profil parser. Indeks respons menghubungkan kontrak dengan fakta asli. Penelusuran data berawal di handler, menggunakan ID simbol dan menghindari siklus. [Markdown](../../../skills/read-codebase/scripts/layer_report.py) mempertahankan tabel bila diagram tidak tersedia. Untuk contoh sequence, garis putus-putus dari klien ke API menandai kecocokan statis. Diagram menampilkan satu kandidat akses model tanpa menyusun operasi lain menjadi urutan eksekusi.

## Uji riwayat

[Matriks P3.5](../P3.5/check_phase.py) lulus 23 tes dalam 88,948 detik. [Matriks tambahan](check_history.py) lulus 9 tes tanpa skip dalam 23,344 detik. H01–H04 menggunakan satu rangkaian. H08 dan H09 memakai ulang skenario gangguan dan Git P3.5 dengan pemeriksaan tambahan terhadap snapshot, hash graph, lane, registrasi dan lokasi pemeriksaan role. Git hanya digunakan dalam fixture sementara.

| ID | Pemeriksaan tambahan dan hasil |
|---|---|
| H01–H02 | GET /tickets tetap sama saat bukti role admin dan member berpindah dari routes ke policy. |
| H03–H04 | C memunculkan satu publisher terkait handler dan satu kandidat consumer. Update tanpa perubahan memakai ulang graph dan menghasilkan fakta identik. Tidak ada sequence UI ke model tanpa bukti lengkap. |
| H05 | Pergantian 403 ke 401 terdeteksi di sequence meskipun ukuran dan mtime tetap sama. S001 tetap menunjukkan 403. |
| H06 | Rename beserta impor menjaga jalur ke data. Penghapusan memutus jalur, pemulihan mengembalikannya. Versi historis tetap dapat dibaca. |
| H07 | Perubahan profil sintetis memicu PROFILE_CHANGED. Fakta tetap identik setelah pembacaan ulang. |
| H08 | Interupsi sebelum commit mempertahankan baseline. Update pemulihan mengikat bukti role ke modul baru. |
| H09 | Perubahan lokal, berkas untracked dan perpindahan branch mempertahankan bukti dari lane yang dipilih. |
| H10 | Ignore model menghilangkan kedua diagram tanpa delta penghapusan palsu. Pemulihan cakupan mengembalikan sequence. |
| H11 | Penghapusan lalu pengembalian panggilan change memulihkan sequence awal. Versi perantara masih menunjukkan jalur yang terputus. |
| H12 | Modul yang hilang menghalangi sequence. Penambahan modul dengan siklus memulihkan jalur dan traversal selesai tanpa duplikasi. |

## Reproduksi

Windows, Python 3.12.10, Node 24.15.0 dan Mermaid 13.0.0. Gunakan lingkungan P2.1 untuk grammar TypeScript. [Replay](check_layers.py) menjalankan kueri CLI dengan `-S`. Pengumpulan baseline memerlukan parser terpasang. Semua sumber adalah fixture lokal yang tidak dijalankan. Tidak ada akses ke proyek contoh privat, broker, layanan HTTP atau database aplikasi.

```powershell
.venv\Scripts\python.exe -I -B -m unittest discover -s tests -p test_layers.py -v
.venv\Scripts\python.exe -I -B docs/verification/P3.5/check_phase.py
.venv\Scripts\python.exe -I -B docs/verification/P5.5/check_history.py
.venv\Scripts\python.exe -I -B docs/verification/P5.5/check_layers.py
.venv\Scripts\python.exe -I -B -m unittest discover -s tests
```

Render SVG hanya untuk verifikasi pengembangan. Instalasi paket sementara memerlukan registry. Referensi yang digunakan adalah [flowchart Mermaid](https://mermaid.js.org/syntax/flowchart.html) dan [sequence diagram Mermaid](https://mermaid.ai/open-source/syntax/sequenceDiagram.html) melalui Context7 untuk sintaks sequence. Tambahkan `--save-example` hanya untuk menyegarkan contoh. Distribusi skill tidak memerlukan Node atau Mermaid.

```powershell
npm.cmd install --prefix .p55-probe --ignore-scripts --no-audit --no-fund --no-save mermaid@13.0.0
.venv\Scripts\python.exe -I -B docs/verification/P5.5/check_layers.py --mermaid .p55-probe/node_modules/mermaid/dist/index.js
```

## Verifikasi dan batas

- Sebelum modul tersedia, enam tes gagal dan pemeriksaan argumen serta inventory lulus. Setelah implementasi, [sembilan tes CLI khusus lapisan](../../../tests/test_layers.py) lulus dalam 46,349 detik. Dua diagram berhasil dirender dan diverifikasi terhadap label, XML dan ketiadaan elemen aktif. Pratinjau disimpan bersama laporan.
- Regresi akhir menjalankan unittest discover per berkas melalui empat proses terisolasi. Sebanyak 20 modul selesai dalam 194,56 detik. Dari 213 tes, 212 lulus dan test_file_symlink dilewati karena izin symlink Windows tidak tersedia. Validasi Skill Creator lulus.
- Pemeriksaan dokumen P0.2 dan P0.4, linimasa P3.3, enam render SVG P4.1, contoh HTML P4.2–P4.3 dan replay beserta batas P5.1–P5.4 lulus. Tidak ada pengujian ulang interaksi browser. Ke-26 kasus penerimaan produk tetap NOT_RUN.
- Laporan menahan kandidat ambigu, method berbeda, label pengujian yang dikenali dan klien terlepas. Heuristik nama tidak dapat mengenali semua mock. Kode mati, identitas layanan, cabang runtime, keberhasilan transaksi dan urutan asinkron belum dapat dipastikan. Diff P3 belum membandingkan kontrak aplikasi.
- Jev tidak tersedia karena kredensial OpenRouter tidak ditemukan. Tidak digunakan model pengganti. Keputusan dan bukti tersimpan di dokumen proyek. Berikutnya P6.1 untuk flow dan deep dengan sumber per langkah.
