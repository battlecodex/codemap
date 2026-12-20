# P0.2 · Hasil pemeriksaan kontrak

**18 Desember 2026 · Lulus untuk contoh dokumentasi** · [Roadmap](../../../ROADMAP.md) · [Handoff](../../../HANDOFF.md)

Lingkungan Windows NT 10.0.26300.0, Python 3.12.10, pustaka standar. Input tetap berupa contoh M, perubahan kontrak sintetis dan urutan A/B/C/C di [contracts.md](../../contracts.md) serta [fixtures.md](../../fixtures.md). Tidak menggunakan proyek privat, jaringan, Git atau seed acak.

## Reproduksi

Dari root pengembangan jalankan [pemeriksa contoh](check_examples.py) tanpa optimasi Python.

```powershell
python -B docs/verification/P0.2/check_examples.py
```

Hasil setelah revisi metrik run gagal, exit code 0. Durasi internal dapat berbeda tiap mesin.

```text
PASS: 8 JSON blocks, 4 hashes, 5 runs, 10 negative cases
PASS: A/B/C/C chain and H01-H12 mapping (8.09 ms total)
```

| Harapan | Hasil teramati |
|---|---|
| JSON dapat dibaca, hash sesuai input | Delapan blok terurai. Hash file sumber, daftar file, profil dan graph sesuai |
| R1–R3 terbit, R4 dan R5 tidak mengganti pointer | Rantai base dan active berakhir pada S003. R2 memakai reuse tanpa parsing baru |
| Contoh invalid menghasilkan diagnosis yang ditentukan | Sepuluh mutasi pada enam jenis objek cocok dengan pemeriksaan lokal |
| Urutan fixture konsisten | Jumlah file 5→6→8→8, induk berurutan dan mode full→incremental→full→reuse. ID H01–H12 sesuai roadmap |

## Review manual

- Pembacaan ulang S003 pada M tetap punya induk walau hash tidak berubah. Dalam proyek tiket, S003 menambah jalur audit. Kedua urutan memakai namespace proyek berbeda.
- A→C menghitung satu perubahan routes.py dan tiga file baru. B→C hanya menambah dua file. Perubahan bentuk respons diuji sebagai skenario terpisah agar perpindahan policy tidak dianggap perubahan kontrak.
- Origin dinamis dengan dua layanan kandidat ditandai unresolved. Perubahan ignore dibedakan dari akses yang hilang dan penghapusan nyata.
- Kasus H01–H12 memiliki skenario tertulis. Pemeriksaan otomatis memeriksa pemetaan ID dan konsistensi urutan awal, tanpa menjalankan skenario filesystem.

## Batas dan pekerjaan berikut

Pemeriksa ini menguji contoh tertentu, bukan validator skema umum. Belum ada tes produk untuk parsing, rollback, concurrency, rendering, host, runtime atau performa. Durasi di atas hanya untuk skrip pemeriksa. Tidak ada konsultasi Jev karena konfigurasi OpenRouter tidak tersedia pada sesi ini. Pemilihan teknologi dijadwalkan di **P0.3**.
