# P0.4 · Tinjauan penerimaan dan penutupan P0

18 Desember 2026 · Windows AMD64 · Python 3.12.10 · [Roadmap](../../../ROADMAP.md) · [Protokol](../../acceptance/README.md)

**Putusan P0.4 dan P0** · DONE untuk spesifikasi, contoh dan acuan manual. Belum ada penilaian jawaban sebuah produk atau sesi agent baru. Tahap berikutnya adalah P1.1.

## Bahan yang diperiksa

[26 pertanyaan](../../acceptance/questions.md) dan [kunci manual](../../acceptance/answer-key.md) disimpan terpisah. Kunci berasal dari [kontrak v1](../../contracts.md), [fixture tiket](../../fixtures.md) dan kondisi uji tambahan. Untuk Q20, diagnostik compiler berasal dari [eksperimen P0.3](../P0.3/RESULTS.md). Kesimpulan tentang batas bukti ditetapkan secara manual. Tidak ada keluaran scanner yang dijadikan kunci.

Tidak diperlukan pembacaan proyek privat atau pemasangan dependency. Akses Jev melalui OpenRouter tetap tidak tersedia. Tidak ada keputusan atau probabilitas model yang digunakan.

## Pemeriksaan yang dijalankan

Dari root pengembangan gunakan pustaka standar Python.

```powershell
python -B docs/verification/P0.4/check_acceptance.py
python -B docs/verification/P0.2/check_examples.py
```

Hasil sesi ini, kedua skrip keluar dengan kode 0. Durasi hanya berlaku untuk pemeriksaan dokumen.

```text
PASS: 26 pairs, H01-H12, F01-F12, 6 negative controls
Document checks only (17.58 ms). No product cases executed.
PASS: 8 JSON blocks, 4 hashes, 5 runs, 10 negative cases
PASS: A/B/C/C chain and H01-H12 mapping (6.69 ms total)
```

[Pemeriksa P0.4](check_acceptance.py) menguji kesesuaian ID, kelengkapan kolom dan rujukan fakta. Enam perubahan negatif di memori ditolak sesuai harapan, yaitu baris hilang, duplikat, tautan ke kunci dari pertanyaan, pemetaan H keliru, fakta F hilang dan batas klaim kosong. Skrip tidak memeriksa kebenaran semantik, keberhasilan isolasi host atau isi jawaban agent.

## Tinjauan manual syarat lulus P0

| Syarat roadmap | Bukti yang dapat dibaca langsung | Kesimpulan |
|---|---|---|
| Read pertama | Kontrak bagian 3–4, run R1 dan manifest M | S001 terbit tanpa induk. ID run dipisah dari ID snapshot dan hash |
| Update identik | Kontrak bagian 3–6, R2 dan diff M | S002 memakai ulang objek, induk S001, nol parsing baru dan diff kosong |
| Perubahan kontrak | Kontrak bagian 6, contoh P-response dan Q16 | Field berubah dari items ke results. Endpoint tetap dan UI berisiko, belum ada bukti gagal saat runtime |
| Gagal scan | Kontrak bagian 2–3, R4 dan R5, Q10 dan Q24 | Partial dibedakan dari error. Keduanya mempertahankan S003 pada contoh M |
| Diff dua versi | Kontrak bagian 6, contoh P-response dua arah dan Q21 | Perubahan dan dampak dinilai sesuai arah. Versi aktif tidak berubah karena kueri |
| Privasi contoh | Pemeriksaan nama, path, label layanan, data tiket dan sumber contoh | Materi uji memakai identitas rekaan, domain .invalid dan path relatif. Tidak memasukkan kode atau identitas proyek privat |

Sebelum penutupan, kontrak dilengkapi contoh diff dua versi yang berisi perubahan agar pembaca bisa membedakan perubahan antarmuka dari perubahan struktur. Tinjauan ini dilakukan penulis. Belum ada validasi independen oleh agent lain.

## Status produk terpisah

| PASS | FAIL | BLOCKED | NOT_RUN |
|---|---|---|---|
| 0 | 0 | 0 | 26 |

Belum ada scanner, fixture aplikasi yang diwujudkan atau hasil uji produk. Simpan respons dan penilaian aktual di direktori run terpisah saat implementasi tersedia. Jangan menyisipkan hasil aktual ke kunci manual.
