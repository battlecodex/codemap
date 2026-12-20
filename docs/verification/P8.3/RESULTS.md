# P8.3 · Uji klien dan riwayat lintas paket

20 Desember 2026 · Windows · Python 3.12.10 · **5/5 klien aktif selesai** · Kiro ditunda oleh pemilik

[42 operasi adapter](adapters.txt) · [Klien dan riwayat bersama](native.txt) · [Codex](codex.txt) · [Matriks dukungan](../../../ROADMAP.md#p8--distribusi-dan-kompatibilitas)

## Yang terbukti

Lima klien lulus 30/30 operasi mandiri dan empat di antaranya lulus 6/6 operasi lintas klien. Pemilik menunda pengujian Kiro setelah uji lokal tanpa login. Kriteria awal enam host masih terbuka.

Enam paket lolos 42 pemeriksaan helper pada [build bersih](../P9.4/check_clean.py) dari 60 input dalam 58,34 detik. SHA-256 keenam ZIP cocok dengan [manifest P9.3](../P9.3/manifest.json). Setiap paket menjalankan enam operasi sendiri. Enam operasi lagi bergantian memakai seluruh paket.

[Uji native](matrix.py) memasang paket pada profil sementara dan membuka proses klien baru untuk setiap tindakan. [Server pengujian](clients.py) hanya mendengarkan di `127.0.0.1`. Respons model ditentukan skrip, memakai token atau alamat acak dan hanya meminta `python -I -B case.py` setelah memeriksa pemicu dan isi skill. Skrip kasus menjalankan helper dari paket terpasang dengan operasi tetap. Setiap langkah harus mengembalikan penanda eksekusi ke klien dan lolos validasi hasil di disk.

Bukti ini mencakup pemuatan instruksi, pemanggilan tool, keluaran helper dan pembacaan ulang snapshot. Pemilihan perintah oleh model produksi, kualitas jawaban dan pemulihan sesi UI belum dievaluasi. Pengujian memakai fixture sintetis dan tidak membutuhkan akun utama.

## Skenario yang diperiksa

| Tahap | Pemeriksaan |
|---|---|
| `read` dengan profil struktural | Versi A dari [fixture tiket](../../../tests/ticket_fixture.py) menghasilkan S001. |
| `update` | Versi B memindahkan aturan akses dari handler ke modul terpisah. Hasilnya S002. |
| `history` | Tepat dua versi dan induk S002 adalah S001. |
| `diff S001 S002` | Hanya `service/routes.py` berubah dan `service/policy.py` ditambahkan. |
| `flow "Board" --at S002` | Alur mencakup Board, GET /tickets, list_tickets dan visible_rows dengan bukti dan batas `http_routing_unverified`. |
| `architecture --at S002` | Helper memberikan Markdown untuk S002 tanpa membuat HTML. |

Tes membandingkan isi dan waktu modifikasi file di proyek sebelum dan sesudah setiap langkah. Hanya penyiapan fixture yang mengubah A menjadi B. Penyimpanan snapshot berada di direktori terpisah. Untuk kasus gabungan, semua klien menggunakan sumber dan penyimpanan yang sama.

## Observasi per host

- **Claude Code 2.1.353**. CLI `-p` memuat skill dari slash dan mengirim `ARGUMENTS` yang sesuai. Bash menjalankan perintah tetap. Lulus 6/6.
- **Codex CLI 0.179.0-alpha.5.1**. [App Server](https://developers.openai.com/codex/app-server/) memuat `$read-codebase` dari `.agents/skills` dalam root sintetis dengan penanda `.git`. [Klien stdio](codex_probe.py) membuat thread sementara. Bila ada permintaan persetujuan, pemeriksa hanya menerima satu kali perintah kasus yang cocok dengan ID panggilan dan direktori uji lokal. Lulus 6/6 melalui `exec_command`. Instalasi global belum diuji.
- **Antigravity CLI 1.5.25**. ACP sebelumnya meminta autentikasi. Di mode `agy -p`, [endpoint Gemini lokal](https://antigravity.google/docs/install/?tab=cli) menerima pemicu dan isi skill yang diperluas. Profil uji hanya menambahkan izin untuk perintah kasus. Lulus 6/6 melalui `run_command`.
- **OpenCode 2.1.4**. ACP pernah menampilkan command terdaftar. Di `run --standalone`, klien meneruskan teks slash. Server memeriksa teksnya lalu meminta tool `skill` dengan ID `read-codebase` dan menunggu isi adapter sebelum meminta `shell`. Lulus 6/6 lewat pemuatan eksplisit. Ekspansi slash otomatis belum terbukti.
- **Hermes Agent vunknown (2026.9.24)** dengan Python 3.14.9. Modul CLI terpasang `hermes_cli.main chat --oneshot` memperluas pemicu dan memanggil `terminal`. Percobaan awal sempat kehabisan waktu dan gagal saat berganti endpoint. Tiap langkah kini menunggu gateway profil sementara berhenti otomatis sebelum berganti endpoint. Lulus 6/6 tanpa memperbaiki launcher utama.
- **Kiro CLI 3.13.0**. Hanya helper lulus. MSI Windows dan ZIP Linux x86_64 berasal dari [distribusi resmi](https://kiro.dev/downloads/). SHA-256 keduanya cocok dengan manifest vendor. Tanda tangan MSI dan executable Windows valid. Ekstraksi sementara tanpa instalasi global. Di Windows, `--version` berhasil, sedangkan `agent validate` dan `chat` gagal menemukan direktori home terisolasi. Pada Docker Linux tanpa jaringan, `agent validate`, `agent list` dan `chat --no-interactive` pada V2 dan V3 meminta login. Proses berhenti sebelum pemicu diuji. Lihat [autentikasi Kiro](https://kiro.dev/docs/cli/authentication/).

[Tiga tes lokal](test_clients.py) memeriksa cakupan izin Codex, penolakan pemicu yang salah dan pencocokan hasil dengan ID panggilan. Ketiganya lulus.

## Riwayat lintas klien

| Operasi | Klien | Hasil |
|---|---|---|
| read | Codex | S001 |
| update | Antigravity | S002 |
| history | OpenCode | S001 → S002 |
| diff | Claude Code | Satu berkas berubah, satu ditambah |
| flow | Codex | Board pada S002 |
| architecture | Antigravity | Markdown S002 tanpa viewer |

## Reproduksi

Gunakan checkout tepercaya, ZIP `dist` sesuai [P8.1](../P8.1/RESULTS.md) dan interpreter `.venv` dengan parser yang dipatok. Sediakan CLI tepercaya yang bersangkutan di PATH. Claude Code di Windows menggunakan Git Bash. `P83_CLAUDE` dapat menunjuk ke executable Claude Code. `P83_HERMES_PYTHON` menunjuk ke Python instalasi Hermes yang menyediakan `hermes_cli.main`. Jalankan hanya kombinasi yang tersedia.

```powershell
$checks = 'docs/verification/P8.3'
.venv\Scripts\python.exe -I -B "$checks/test_clients.py" -v
.venv\Scripts\python.exe -I -B "$checks/matrix.py"
.venv\Scripts\python.exe -I -B "$checks/matrix.py" --native claude-code
.venv\Scripts\python.exe -I -B "$checks/matrix.py" --native codex
.venv\Scripts\python.exe -I -B "$checks/matrix.py" --native antigravity
.venv\Scripts\python.exe -I -B "$checks/matrix.py" --native opencode
.venv\Scripts\python.exe -I -B "$checks/matrix.py" --native hermes
.venv\Scripts\python.exe -I -B "$checks/matrix.py" --native codex antigravity opencode claude-code
```

## Sisa verifikasi Kiro

Uji lokal memakai rilis 3.13.0 dari [manifest stabil](https://prod.download.cli.kiro.dev/stable/latest/manifest.json). Untuk mengulang uji tanpa akun, gunakan profil kosong, tanpa kredensial, dan pasang paket skill di sana. Uji Linux menggunakan image `python:3.12-slim` dengan jaringan dimatikan. Perintah berikut berhenti pada pemeriksaan login. Jangan menjalankannya di profil utama.

```sh
kiro-cli chat --v3 --no-interactive '/read-codebase read'
kiro-cli chat --v2 --no-interactive '/read-codebase read'
```

Setelah pemilik mengizinkan akses terautentikasi, pasang ZIP Kiro di profil uji terpisah sesuai [panduan host](../../host-adapters.md). Jalankan enam operasi di atas dengan `/read-codebase`, masing-masing di sesi baru. Periksa isi snapshot dan keluaran yang sama seperti pada `verify` di `matrix.py`. Konfirmasi bahwa klien memuat skill dan benar-benar memanggil helper. Login atau daftar agent saja belum memenuhi P8.3. Simpan versi, operasi dan hasil yang disanitasi. Jangan bagikan log mentah, prompt sistem, ID, token atau jalur pribadi.

[Regresi awal](regression.txt) mendahului putaran ini. [Regresi P9.4](../P9.4/RESULTS.md) mencakup 297 tes. Perubahan putaran ini terbatas pada alat verifikasi dan dokumentasi. Jev belum tersedia melalui OpenRouter.
