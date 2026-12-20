# read-codebase · Roadmap pengembangan

[Master plan](MASTER-PLAN.md) · [Handoff terkini](HANDOFF.md)

Gunakan ID pekerjaan di bawah untuk membagi sesi. Status awal seluruh pekerjaan adalah **TODO** kecuali yang ditandai secara eksplisit. Dokumen ini menjadi sumber status fase. Handoff menyimpan titik lanjut dan kendala sesi terakhir.

## Cara mengelola pekerjaan

1. Baca batas pengguna dan keputusan di master plan. Periksa keadaan berkas dan bukti yang benar-benar tersedia.
2. Pilih pekerjaan terkecil yang siap. Tandai `DOING`. Catat prasyarat yang belum tersedia sebagai `BLOCKED` beserta alasannya.
3. Tetapkan hasil yang dapat diamati dan tambahkan kasus uji sebelum mengubah implementasi. Gunakan hanya fixture yang diizinkan untuk tes tulis.
4. Jalankan tes terfokus, regresi terkait dan peninjauan perubahan. Simpan catatan yang sudah disanitasi di `docs/verification/<ID>/RESULTS.md` ketika implementasi dimulai.
5. Tandai `DONE` hanya jika hasil dan bukti memenuhi kriteria. Bedakan pengujian yang gagal, dilewati dan belum dijalankan. Perbarui handoff dalam sesi yang sama.

Setiap catatan hasil memuat ID, lingkungan dan versi, input atau seed, perintah aktual, hasil yang diharapkan dan diamati, durasi, masalah tersisa, serta lokasi artefak yang aman dibagikan. Tidak perlu mengarang nomor commit bila Git belum tersedia.

## Urutan dan keluaran

| Fase | Prasyarat | Hasil yang dapat didemokan | Status |
|---|---|---|---|
| P0 | Arahan produk | [Kontrak dan acuan penerimaan](docs/verification/P0.4/RESULTS.md) | DONE |
| P1 | P0 | [Inventaris, baseline dan laporan CLI](docs/verification/P1.4/RESULTS.md) | DONE |
| P2 | P1 | [Graph dasar yang dapat ditelusuri dan uji interoperabilitas](docs/verification/P2.4/RESULTS.md) | DONE |
| P3 | P2 | [Update, read ulang, riwayat dan diff](docs/verification/P3.5/RESULTS.md) | DONE |
| P4 | P3 | [Diagram dan viewer historis](docs/verification/P4.4/RESULTS.md) | DONE |
| P5 | P3 | [Penelusuran frontend, backend, data dan izin](docs/verification/P5.5/RESULTS.md) | DONE |
| P6 | P4, P5 | [Flow, impact, ask, verifikasi dan serah terima](docs/verification/P6.4/RESULTS.md) | DONE |
| P7 | P6 | Benchmark, regresi dan pengujian privasi | DONE |
| P8 | P7 | Paket lintas host dan matriks kompatibilitas | DOING |
| P9 | P8 | [Kandidat lokal dan batas dukungan](RELEASE-CANDIDATE.md) | DONE lokal · Rilis publik menunggu P8 |

**Demo pertama** selesai setelah P3. **Beta fitur** membutuhkan P4–P6. **Kandidat publik** membutuhkan P7–P9. P4 dan P5 boleh dikerjakan dalam urutan mana pun setelah kontrak P3 stabil.

## P0 · Kontrak dan contoh acuan

- [x] **P0.1** Susun master plan, roadmap, batas read-only, desain riwayat dan handoff.
- [x] **P0.2** [Kontrak](docs/contracts.md) dan [fixture sintetis](docs/fixtures.md) mendefinisikan tata bahasa perintah, keluaran sukses/gagal, status parsial, ID proyek, snapshot, graph, diff dan aturan kompatibilitas. [Bukti pemeriksaan contoh valid dan invalid](docs/verification/P0.2/RESULTS.md).
- [x] **P0.3** [Pemilihan parser, penyimpanan dan distribusi](docs/technology-selection.md) mencakup alternatif, offline, lisensi dan risiko. [Bukti uji Windows tanpa Git](docs/verification/P0.3/RESULTS.md) mencatat batas uji dan akses Jev yang belum tersedia.
- [x] **P0.4** [26 pertanyaan](docs/acceptance/questions.md), [kunci manual](docs/acceptance/answer-key.md) dan [protokol penilaian](docs/acceptance/README.md) terpisah dari respons aktual. [Tinjauan penutupan P0](docs/verification/P0.4/RESULTS.md) mencatat 26 kasus produk belum dijalankan.

**Lulus bila** agent berikutnya dapat menentukan hasil read awal, update tanpa perubahan, perubahan kontrak, kegagalan scan, dan diff dua versi hanya dari contoh kontrak. Pastikan contoh publik bebas data proyek privat.

## P1 · Scanner dan baseline read-only

- [x] **P1.1** [Kerangka skill](skills/read-codebase/SKILL.md), [CLI pemeriksaan awal](skills/read-codebase/scripts/read_codebase.py), konfigurasi lokasi output eksternal dan [tes pemicu eksplisit](tests/test_cli.py). [Bukti uji dan batasan](docs/verification/P1.1/RESULTS.md).
- [x] **P1.2** [Inventaris lokal](skills/read-codebase/scripts/inventory.py) dan [aturan ignore](skills/read-codebase/scripts/ignore_rules.py) mencakup pengecualian, batas ukuran, deteksi stack, statistik, normalisasi path dan tautan. [Bukti uji Windows dan Linux](docs/verification/P1.2/RESULTS.md).
- [x] **P1.3** [Snapshot inventaris](skills/read-codebase/scripts/baseline.py), identitas proyek, hash deterministik, metadata Git opsional dan [penyimpanan SQLite](skills/read-codebase/scripts/snapshot_store.py). [Bukti Windows dan Linux](docs/verification/P1.3/RESULTS.md).
- [x] **P1.4** [Read, quick dan status](skills/read-codebase/scripts/operations.py), [laporan Markdown/JSON](skills/read-codebase/scripts/reports.py), batas cakupan dan [verifikasi penutupan P1](docs/verification/P1.4/RESULTS.md).

**Lulus bila** dua pembacaan identik menghasilkan fingerprint sama. Proyek tanpa Git, working tree kotor, file baru, file tak terbaca dan target read-only ditangani. Bandingkan daftar file serta hash target sebelum dan sesudah. Periksa juga percobaan tulis yang diblokir dan ketiadaan rahasia sintetis di output.

## P2 · Graph struktural

- [x] **P2.1** [Graph deklarasi](skills/read-codebase/scripts/structure.py), ekstraksi modul, import dan ekspor [Python](skills/read-codebase/scripts/python_structure.py) serta [TS dan TSX](skills/read-codebase/scripts/typescript_structure.py). [Bukti uji](docs/verification/P2.1/RESULTS.md) mencakup posisi, parse error, bahasa tanpa parser dan [laporan sintetis](docs/verification/P2.1/example/INDEX.md).
- [x] **P2.2** [Lookup lokal](skills/read-codebase/scripts/module_paths.py) dan [resolver](skills/read-codebase/scripts/resolver.py) menangani import relatif, alias, re-export, siklus dan simbol bernama sama. Relasi ambigu tetap UNKNOWN. [Hasil uji dan batas](docs/verification/P2.2/RESULTS.md) beserta [contoh S002](docs/verification/P2.2/example/INDEX.md).
- [x] **P2.3** [Kueri graph](skills/read-codebase/scripts/graph_query.py) untuk pencarian simbol, pemanggil langsung, tetangga, [jalur terbatas](docs/verification/P2.3/example/path.md) dan [ekspor JSON](docs/verification/P2.3/example/graph.json) per snapshot. [Bukti verifikasi](docs/verification/P2.3/RESULTS.md) mencakup ID stabil, lokasi panggilan dan kompatibilitas historis.
- [x] **P2.4** [Evaluasi format eksternal 0.9.131](docs/verification/P2.4/RESULTS.md) dengan keluaran AST sintetis default dan berarah. [Pembandingan](research/interop/P2.4/example/comparison.json) memisahkan versi, ID, asal bukti dan confidence. Impor otomatis ditunda karena tidak ada ikatan hash file ke snapshot. [Core mandiri lulus](research/interop/P2.4/check_core.py).

**Lulus bila** semua fakta wajib yang ditentukan manual untuk fixture dasar ditemukan, tidak ada relasi salah pada kasus negatif, tidak ada edge menggantung, dan penambahan baris kosong hanya menggeser bukti. Uji core secara mandiri.

## P3 · Snapshot, update dan diff

- [x] **P3.1** [Publikasi dan pemulihan snapshot](docs/verification/P3.1/RESULTS.md) dengan ID run, parent per lane, objek berbasis hash, manifest per versi, transaksi SQLite, penguncian sejak sebelum scan dan `--recover`. [Interupsi H08](tests/test_recovery.py) dan [isolasi lane](docs/verification/P3.1/check_lanes.py) diuji dengan fixture sintetis.
- [x] **P3.2** [Pembandingan file dan cache sintaks](docs/verification/P3.2/RESULTS.md) mencakup tambah, hapus, ubah, rename unik, [dampak dependensi balik](docs/verification/P3.2/example/delta.json) dari graph lama dan baru, invalidasi berdasarkan profil, cakupan dan konfigurasi serta fallback penuh. Update diuji secara internal.
- [x] **P3.3** [Update, history, show dan diff](docs/verification/P3.3/RESULTS.md) melalui CLI lokal, termasuk update pertama, no-op, read ulang paksa, pemilihan versi lintas lane dan [ringkasan perubahan arsitektur](docs/verification/P3.3/example/diff.md) terpisah dari file dan bukti.
- [x] **P3.4** [Kesetaraan update dan read penuh independen](docs/verification/P3.4/RESULTS.md) teruji pada [31 pasangan](docs/verification/P3.4/matrix.md) dengan input dan profil identik serta indeks referensi baru. Fakta terurut, bukti, unresolved, siklus, cakupan dan hash cocok. Kontrol negatif menangkap bukti usang dan relasi tertinggal.
- [x] **P3.5** [Matriks H01–H12](docs/verification/P3.5/check_phase.py) lulus untuk riwayat dan graph statis. [Hasil P3.5](docs/verification/P3.5/RESULTS.md) mencakup versi lama setelah penghapusan, branch dan proyek kembar, cache rusak, interupsi sebelum commit, batas ruang SQLite, akses ditolak, perubahan saat scan dan dua penulis bersamaan.

**Lulus bila** seluruh matriks riwayat di bawah lolos. Versi lama tetap dapat dibuka, kegagalan tidak menggeser pointer aktif, dan perubahan cakupan tidak dilaporkan sebagai penghapusan arsitektur.

### Matriks riwayat wajib

Gunakan salinan fixture sintetis terisolasi. Mulai tiap skenario dari baseline bersih kecuali urutan H01–H04.

| ID | Tindakan | Hasil yang harus diperiksa |
|---|---|---|
| H01 | Read versi A tanpa Git | S001, satu baseline tanpa induk, bukti dapat ditelusuri |
| H02 | Ekstrak aturan izin ke modul baru, update B | S002 menunjuk S001, dependency baru, kontrak API tetap |
| H03 | Tambahkan worker dan event, read penuh C | S003 menunjuk S002, diff 1→3 dan 2→3 berbeda sesuai fakta |
| H04 | Update tanpa perubahan | S004, diff kosong, objek graph identik dipakai ulang |
| H05 | Ubah isi dengan ukuran dan mtime sama | Hash baru terdeteksi meski metadata sama |
| H06 | Rename, hapus, lalu buat ulang file | Relasi usang hilang, sumber historis diberi label benar |
| H07 | Ubah alias global atau versi parser | Invalidasi luas, alasan tercatat, tidak ada diff semu |
| H08 | Putus proses saat publikasi | Baseline terakhir utuh dan run berikutnya pulih |
| H09 | Ubah file belum di-commit, buat file untracked, pindah branch | Perubahan lokal terbaca, asal versi tidak tercampur |
| H10 | Kecualikan folder atau cabut akses baca | Cakupan berubah atau run gagal, tidak ada penghapusan palsu |
| H11 | Tambah lalu hapus dependency pada dua update | Diff akhir bisa kosong, peristiwa antara tetap terlihat |
| H12 | Buat siklus dan tambahkan resolver untuk import lama | Traversal berhenti dan unresolved lama diperbarui |

## P4 · Visualisasi dan linimasa

- [x] **P4.1** [Diagram sistem dan modul](docs/verification/P4.1/RESULTS.md) melalui `architecture [--at S001]`. Mermaid dan tabel berasal dari baris yang sama. [S001](docs/verification/P4.1/example/S001.md) dan [S003](docs/verification/P4.1/example/S003.md) memuat arah dependensi, cakupan, batas inferensi dan bukti per versi.
- [x] **P4.2** [Viewer HTML offline](docs/verification/P4.2/RESULTS.md) untuk satu snapshot melalui `architecture` dengan `--save-viewer`. [Contoh S003](docs/verification/P4.2/example/graph.html) menyediakan pencarian modul dan simbol, zoom, pan, filter perkiraan lapisan, panel bukti, keyboard dan daftar.
- [x] **P4.3** [Pembanding dua snapshot](docs/verification/P4.3/RESULTS.md) melalui `diff S001 S003` dan flag CLI `--save-viewer`. [Contoh interaktif](docs/verification/P4.3/example/graph.html) menyediakan pemilih versi, pembalikan arah, legenda teks, posisi bersama dan bukti per sisi. [Cakupan berbeda](docs/verification/P4.3/example/limited.html) membatasi perbandingan.
- [x] **P4.4** [Uji offline](docs/verification/P4.4/RESULTS.md) untuk graph kosong, kecil, padat dan label berbahaya pada satu dan dua versi. [Tetangga per halaman](docs/verification/P4.4/dense.png), bukti historis setelah perubahan, perpindahan dan penghapusan file serta [modul baru S003](docs/verification/P4.4/new-module.png) terverifikasi.

**Lulus bila** pengguna bisa membuka S001, memilih S003, menemukan modul baru dan memeriksa bukti tanpa jaringan. Verifikasi visual di browser dengan screenshot dan catatan interaksi. Diagram dan tampilan teks harus konsisten.

## P5 · Pemahaman aplikasi lintas lapisan

- [x] **P5.1** [Penelusuran frontend statis](docs/verification/P5.1/RESULTS.md) melalui `frontend [--at S001]`. [Contoh tiket](docs/verification/P5.1/example/frontend.md) menghubungkan route UI, komponen, event, state, form, validasi dan wrapper HTTP. Origin dari environment dan rewrite tetap belum diketahui.
- [x] **P5.2** [Registrasi backend FastAPI](docs/verification/P5.2/RESULTS.md) melalui `backend [--at S001]`. [Contoh dua layanan](docs/verification/P5.2/example/backend.md) memisahkan URL identik dan menelusuri prefix bertingkat, method, middleware, dependency, pemeriksaan role dan cabang error.
- [x] **P5.3** [Deklarasi dan akses data](docs/verification/P5.3/RESULTS.md) melalui `database [--at S001]`. [Contoh tiket](docs/verification/P5.3/example/database.md) memisahkan model ORM, relasi, arah migrasi, kandidat baca dan tulis, transaksi serta cache. Keadaan database aktif tetap tidak diketahui.
- [x] **P5.4** [Event, worker dan layanan eksternal](docs/verification/P5.4/RESULTS.md) melalui `events [--at S001]`. [Contoh antrean audit](docs/verification/P5.4/example/events.md) memisahkan publish, deklarasi consumer, opsi retry dan HTTP. Kecocokan statis tidak membuktikan pengiriman atau konsumsi.
- [x] **P5.5** [Laporan lintas lapisan](docs/verification/P5.5/RESULTS.md) melalui `layers [--at S001]`. [Contoh tiket](docs/verification/P5.5/example/layers.md) memuat tabel kontrak API, cabang izin, [ERD](docs/verification/P5.5/example/erd.svg) dan [sequence diagram](docs/verification/P5.5/example/sequence.svg). [H01–H12](docs/verification/P5.5/check_history.py) lulus dengan relasi baru.

**Lulus bila** satu aksi UI dapat ditelusuri sampai akses data dengan cabang izin, dan satu alur asinkron menunjukkan batas bukti. Rute yang mirip, mock, dead code dan rencana di dokumentasi tidak otomatis menjadi flow aktif.

## P6 · Analisis semantik dan onboarding agent

- [x] **P6.1** [Penelusuran alur statis](docs/verification/P6.1/RESULTS.md) dengan `flow` dan pembacaan penuh `deep`. [Daftar tiket](docs/verification/P6.1/example/tickets.md) dan [form tiket](docs/verification/P6.1/example/form.md) menampilkan urutan kandidat, keputusan role, alternatif, error, efek samping dan bukti setiap langkah.
- [x] **P6.2** [Analisis dampak](docs/verification/P6.2/RESULTS.md) dengan `impact`. [Audit](docs/verification/P6.2/example/audit.md) dan [penyimpanan](docs/verification/P6.2/example/storage.md) memisahkan pemanggil langsung, dampak transitif, kandidat tes dan asumsi. Usulan perubahan berstatus `PLANNED`.
- [x] **P6.3** [Pertanyaan dan verifikasi](docs/verification/P6.3/RESULTS.md). `ask` memilih [subgraph aturan akses](docs/verification/P6.3/example/access.md) dalam anggaran konteks. `verify` memeriksa hash, referensi, [konflik potensial](docs/verification/P6.3/example/conflict.md) dan [bukti kedaluwarsa](docs/verification/P6.3/example/history.md).
- [x] **P6.4** [INDEX ringkas](docs/verification/P6.4/example/INDEX.md) dan [prosedur agent baru](skills/read-codebase/SKILL.md). [Pembukaan ulang](docs/verification/P6.4/example/reopened.md) memeriksa versi, sumber dan dependensi. [Pembatalan ringkasan](docs/verification/P6.4/example/invalidated.md) mempertahankan riwayat. [Hasil pengujian](docs/verification/P6.4/RESULTS.md).

**Lulus bila** agent dengan sesi baru dapat menjawab pertanyaan acuan dan menolak kesimpulan yang tidak didukung. Uji dokumentasi yang bertentangan, endpoint dinamis, alur gagal dan kode tanpa tes runtime.

## P7 · Benchmark, privasi dan keandalan

- [x] **P7.1** [Generator deterministik](tests/benchmark_fixture.py) untuk 100, 1.000 dan 10.000 file Python atau TypeScript. [30 konfigurasi](docs/verification/P7.1/matrix.json) memvariasikan kepadatan, kedalaman impor dan pemakaian modul bersama. [Hasil dan batas verifikasi](docs/verification/P7.1/RESULTS.md).
- [x] **P7.2** [Satu putaran](docs/verification/P7.2/RESULTS.md) pada 100, 1.000 dan 10.000 file TypeScript meliputi baca awal, baca ulang, update kosong, lokal, 1%, modul bersama, konfigurasi global, diff jauh dan buka versi lama. [Runner](tests/benchmark_runner.py) dan [kondisi mesin serta cache](docs/verification/P7.2/environment.json).
- [x] **P7.3** [Lima putaran per skenario](docs/verification/P7.3/RESULTS.md) mencakup 135 pengukuran, RAM puncak, byte baca, parsing, indeks, konteks AI, selisih fakta dan 100 update kosong. [Agregat](docs/verification/P7.3/summary.json) dan [diagnosis](docs/verification/P7.3/stages.json). Median satu file lokal 85,1% dari baca awal pada 10.000 file. Target performa di bawah 50% belum tercapai.
- [x] **P7.4** [Audit privasi dan keandalan](docs/verification/P7.4/RESULTS.md) mencakup penanda rahasia, instruksi palsu, traversal, junction, hardlink, file besar, input rusak, log, cache, laporan dan ekspor. [CLI terisolasi](docs/verification/P7.4/audit.json) dan [delapan viewer offline](docs/verification/P7.4/viewer.txt) lulus. Symlink file asli dilewati karena hak Windows 1314.
- [x] **P7.5** [Pilot privat read-only](docs/verification/P7.5/RESULTS.md) selesai dengan validasi masukan, deep, update tanpa perubahan, diff, verifikasi, indeks dan viewer offline. [Alat pilot](docs/verification/P7.5/pilot.py) dan [tes sintetis](tests/test_pilot.py) tersedia tanpa artefak privat.

**Kriteria wajib** adalah nol perbedaan fakta deterministik terhadap full read untuk input dan profil sama, nol perubahan target, nol kebocoran penanda rahasia sintetis, dan nol duplikasi payload graph pada no-op. Hitung precision dan recall per jenis relasi terhadap jawaban acuan, termasuk jumlah kasus dan kesalahan.

**Target awal yang perlu diukur** adalah nol pemanggilan parser untuk update identik dengan cache valid, dan median update satu file daun di bawah 50% waktu cold read pada fixture 10.000 file. Jika meleset, uraikan biaya per tahap dan putuskan optimasi atau penyesuaian target berdasarkan data. Jangan menjanjikan angka tersebut sebelum pengukuran.

## P8 · Distribusi dan kompatibilitas

- [x] **P8.1** [Enam paket](docs/host-adapters.md) dari satu sumber. Validator Skill Creator, pemeriksaan referensi, metadata dan uji helper dari ZIP lulus. [Hasil uji lokal](docs/verification/P8.1/RESULTS.md) dan [tes paket](tests/test_packages.py) tersedia. Matriks di bawah mencatat hasil P8.3.
- [x] **P8.2** [Instalasi terkelola](docs/host-adapters.md#instalasi-terkelola) lulus di enam profil simulasi dan satu profil gabungan. [Tes](tests/test_install.py) mencakup pemasangan ulang, upgrade, bentrok alias, pemulihan OpenCode, uninstall dan riwayat yang tetap terbaca. [Hasil P8.2](docs/verification/P8.2/RESULTS.md) belum mencakup pemanggilan klien asli.
- [ ] **P8.3** 5/5 klien aktif selesai · Kiro ditunda · [Bukti klien](docs/verification/P8.3/RESULTS.md). Lima klien lulus pemicu, read, update, history, diff, flow, sesi baru dan Markdown tanpa viewer. Empat klien berbagi snapshot. Pemilik menunda uji chat Kiro. Kriteria enam host tetap terbuka.
- [ ] **P8.4** BLOCKED · [Pemeriksaan core](docs/verification/P8.4/RESULTS.md) lulus dengan hasil identik pada Windows 11 x64 dan Linux x86_64 di Docker. Sesuai keputusan pengguna, macOS ditunda sampai repo siap. [Workflow manual](.github/workflows/core-portability.yml) tersedia untuk tiga OS. Matriks di bawah hanya mencatat integrasi klien P8.3.

| Host | Versi dan OS | Panggilan utama | Alias read/update | Alur lintas sesi | Bukti |
|---|---|---|---|---|---|
| Claude Code | 2.1.353 · Windows | Slash dan Bash teruji dengan respons sintetis | Tidak didaftarkan | 6/6 proses baru | [Log](docs/verification/P8.3/native.txt) |
| Codex | 0.179.0-alpha.5.1 · Windows | `$read-codebase` dan eksekusi perintah via App Server di proyek uji | Tidak didaftarkan | 6/6 proses baru | [Log](docs/verification/P8.3/codex.txt) |
| Antigravity | agy 1.5.25 · Windows | Slash dan `run_command` lewat endpoint Gemini sintetis | Tidak didaftarkan | 6/6 proses baru | [Log](docs/verification/P8.3/native.txt) |
| Kiro | CLI 3.13.0 · Windows dan Linux | Windows gagal mengenali home uji, Linux meminta login | Tidak didaftarkan | Ditunda | [Catatan](docs/verification/P8.3/RESULTS.md) |
| OpenCode | 2.1.4 · Windows | Command ACP terdaftar, tool skill dan shell dengan respons sintetis | Tidak didaftarkan | 6/6 proses baru | [Log](docs/verification/P8.3/native.txt) |
| Hermes Agent | vunknown (2026.9.24) · Windows | Chat sekali jalan via modul CLI dan terminal bawaan | Tidak didaftarkan | 6/6 proses baru | [Log](docs/verification/P8.3/native.txt) |

**Lulus bila** tiap host punya jalur pemanggilan yang berfungsi dan bukti dari klien nyata. Bila alias dicadangkan, uji dan dokumentasikan bentuk lengkap. Simulasi adapter saja belum cukup untuk klaim kompatibilitas.

## P9 · Kandidat rilis GitHub

- [x] **P9.1** [README publik](README.md) dengan kredit [@BattleCodex](https://github.com/BattleCodex), [quickstart](docs/quickstart.md), [contoh](examples/quickstart.py), batas dukungan, pemulihan, penghapusan data dan [template bug](.github/ISSUE_TEMPLATE/bug_report.md). [Uji salinan bersih](docs/verification/P9.1/RESULTS.md) lulus pada Windows dan Linux. P8.3 dan P8.4 tetap terbuka sebelum rilis.
- [x] **P9.2** [Demo A → B → C](docs/verification/P9.2/RESULTS.md), [screenshot](docs/verification/P9.2/tickets.png), enam diagram dan tiga diff. [Runner](examples/tickets.py) lulus lima putaran di Windows dan satu di Linux. Cache terpakai, median kedua update pada fixture kecil lebih lama dari baca awal.
- [x] **P9.3** [MIT License](LICENSE) · Copyright (c) 2026 BattleCodex. [Audit enam paket dan latihan rollback](docs/verification/P9.3/RESULTS.md) lulus di Windows dan Linux. [Atribusi](THIRD_PARTY_NOTICES.txt), [changelog](CHANGELOG.md) dan [versi, migrasi serta rollback](docs/versioning.md) tersedia.
- [x] **P9.4** [Regresi dan audit lokal](docs/verification/P9.4/RESULTS.md) pada Windows dan Linux. Enam paket dari salinan bersih, 42 operasi per OS, 31 modul regresi dan [daftar sumber](docs/verification/P9.4/source-files.txt). [Workflow CI](.github/workflows/core-portability.yml) diperiksa lokal. Eksekusi GitHub Actions dan macOS masih menunggu repo siap sesuai P8.4.
- [x] **P9.5** [Ringkasan kandidat dan keterbatasan](RELEASE-CANDIDATE.md) serta [tinjauan lokal](docs/verification/P9.5/RESULTS.md) selesai. Enam paket dan kedua demo lulus ulang di Windows. Kandidat belum dipublikasikan. P8.3, P8.4 dan GitHub Actions masih terbuka. Push, tag dan publikasi menunggu tujuan dan izin pemilik.

**Lulus bila** pengguna baru dapat memasang paket dari artefak bersih, menjalankan demo dan memperoleh hasil sesuai dokumentasi. Bedakan status siap rilis dari sudah dipublikasikan.

## Usulan pengembangan lanjutan

[Peta fitur dan kriteria uji](docs/feature-roadmap.md) memprioritaskan percepatan update, pengelompokan modul lintas snapshot, tinjauan perubahan, panduan per modul dan integrasi dokumen. Evaluasi untuk fase berikutnya. Usulan ini belum menjadi fitur rilis.
