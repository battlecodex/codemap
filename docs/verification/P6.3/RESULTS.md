# P6.3 · Pertanyaan dan verifikasi bukti

19 Desember 2026 · Lulus pada fixture sintetis · [Kontrak](../../contracts.md) · [Handoff](../../../HANDOFF.md)

## Jawaban acuan

`/read-codebase ask "Siapa boleh melihat tiket?" --at S001` memilih graph deep S001 saat S002 aktif. [Contoh hasil](example/access.md) menunjukkan bahwa `GET /tickets` memanggil `visible_rows`. Dalam implementasi sintetis S001, admin mendapat semua baris yang diterima fungsi, member mendapat baris milik pengguna itu sendiri, dan role lain mendapat daftar kosong. Bukti cabang ada di `service/policy.py` baris 3, 5 dan 7. Resolusi `require_user` belum lengkap. Respons pengguna anonim dan keberhasilan autentikasi tidak dapat dipastikan dari bukti ini.

[Pemilih bukti](../../../skills/read-codebase/scripts/ask.py) awalnya berhenti pada kecocokan longgar nama `list_tickets`. Tes dua bahasa mengungkap bahwa cabang izin tidak ikut terbaca. Setelah urutan pencarian diperbaiki, pemilihan khusus akses juga mengeluarkan detail audit dan UI. Konteks berkurang dari 16.325 ke 8.402 byte dari batas 16.384, dengan 3 simpul, 1 relasi panggilan, 5 fakta dan 20 bukti. Hasil akhir tidak terpotong. Satuan ini mengukur JSON kanonis `context` saja. Biaya memuat graph penuh dan panjang respons host berada di luar anggaran tersebut.

## Verifikasi satu versi

[Replay](check_evidence.py) membuat fixture tiket C dalam direktori sementara dan menambahkan README sintetis. Kueri `-I -B -S` mencocokkan hash dan waktu modifikasi input serta indeks sebelum dan sesudah permintaan. Penanda privat tidak muncul di keluaran atau indeks.

| Kondisi | Hasil teramati |
|---|---|
| S001 aktif dan input masih sama | [Konflik](example/conflict.md) antara POST di README dan registrasi GET untuk /tickets. Integritas ok, kesegaran current, exit 2 |
| README diperbaiki dan kebijakan diubah, lalu update | S002 current. Hasil aktif tidak memuat aturan admin lama |
| File kebijakan dihapus dari fixture setelah S002 | [Verifikasi S001](example/history.md) mencatat 1 file berubah, 1 tidak tersedia, 11 dari 69 bukti tidak cocok, integritas ok. Dokumen baru tidak dipakai untuk menyimpulkan konflik versi lama |
| Referensi rusak walau checksum graph dihitung ulang | BROKEN_REFERENCE, exit 1. Objek dengan isi yang tidak sesuai checksum menghasilkan INDEX_CORRUPT |
| Inventaris saat ini tidak lengkap | Kesegaran unknown dan jumlah perubahan null. Sumber tidak dinyatakan terhapus |

[Verifikator](../../../skills/read-codebase/scripts/verify.py) memeriksa satu snapshot terhadap direktori kerja. Dua pemindaian inventaris aman menambah biaya baca. Tidak ada checkout, perbaikan, publikasi versi atau eksekusi program target. Konflik dokumentasi dibatasi pada baris metode dan path eksplisit di Markdown yang hash-nya cocok. Pertanyaan bebas, endpoint dinamis, prosa kebijakan, perilaku runtime dan kesetaraan lintas host belum terjamin. [Renderer Markdown](../../../skills/read-codebase/scripts/evidence_report.py) menampilkan lokasi dan awalan hash. Gunakan JSON untuk bukti lengkap.

## Pengujian lokal

- [13 tes P6.3](../../../tests/test_evidence.py) lulus dalam 48,209 detik. Cakupan tambahan meliputi pemanggil berkualifikasi, hasil ambigu, anggaran 512 byte, kebijakan tak diketahui, perubahan cakupan, duplikasi registrasi dan versi yang tidak ada.
- Regresi 22 modul sebelumnya dalam empat proses paralel selesai dalam 205,58 detik. Total gabungan 246 tes, 245 lulus, 0 gagal, 1 dilewati. Pemeriksaan ulang `test_file_symlink` mengonfirmasi ketiadaan hak symlink Windows.
- Replay P3.3, P4.1–P4.3, P5.1–P5.5 termasuk H01–H12, P6.1 dan P6.2 lulus. Render SVG tidak diuji ulang. Pemeriksaan dokumen P0.2 dan P0.4 lulus. Status uji produk 26 pasangan penerimaan tetap NOT_RUN.
- Replay P6.3 cocok dengan tiga laporan tersimpan. Validasi Skill Creator lulus. Kredensial OpenRouter tidak tersedia sehingga tidak ada penilaian Jev atau model pengganti.

Dari root proyek dengan lingkungan parser terpasang, jalankan perintah berikut. Baris terakhir menjalankan regresi penuh secara berurutan.

```powershell
.venv\Scripts\python.exe -I -B -m unittest discover -s tests -p test_evidence.py -v
.venv\Scripts\python.exe -I -B docs/verification/P6.3/check_evidence.py
.venv\Scripts\python.exe -I -B docs/verification/P6.2/check_impact.py
.venv\Scripts\python.exe -I -B -m unittest discover -s tests
```

Tahap berikutnya adalah P6.4 untuk INDEX per versi dan pembukaan kembali melalui agent lain.
