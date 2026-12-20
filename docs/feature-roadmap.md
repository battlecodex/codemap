# Arah pengembangan setelah kandidat rilis

[Roadmap rilis](../ROADMAP.md) · [Kemampuan saat ini](../README.md) · [Kontrak data](contracts.md)

Tujuan berikutnya adalah membantu agent menjawab pertanyaan yang lebih sulit dengan bukti yang dapat dibuka kembali. Gunakan perilaku yang bermanfaat sebagai acuan. Rancang implementasi sendiri berdasarkan model data proyek, ukur hasilnya pada fixture bersama dan catat asal setiap dependensi. Semua usulan di bawah masih menunggu implementasi atau evaluasi.

## Fitur yang sudah bisa dipakai

- `graph search`, `callers`, `neighbors` dan `path` sudah mencari hubungan antarsimbol. Gunakan operasi ini sebagai dasar navigasi.
- `read` struktural, `deep`, `update`, `history` dan `diff` sudah menghubungkan perubahan dengan snapshot. `flow` dan `impact` membantu memeriksa kandidat dampak.
- `index`, `verify`, `ask` dan viewer offline menyediakan titik masuk untuk sesi lanjutan. Bukti historis terikat ke versi dan statusnya perlu dibedakan dari kondisi terbaru.

## Usulan dan cara mengujinya

| Prioritas | Kebutuhan | Implementasi yang diusulkan | Bukti yang diperlukan |
|---|---|---|---|
| 1 | Update proyek besar lebih cepat | Ukur waktu penelusuran file, resolusi dependensi dan penulisan SQLite secara terpisah. Batasi pekerjaan ulang pada modul terdampak jika hasil tetap setara | Pada [benchmark 10.000 file](verification/P7.3/RESULTS.md), target median perubahan satu file di bawah 50% pembacaan awal. Bandingkan graph dan bukti dengan pembacaan bersih |
| 2 | Peta modul dan titik ketergantungan utama | Kelompokkan modul berdasarkan import dan panggilan. Tampilkan keterkaitan antarkelompok serta modul yang banyak dipakai. Pertahankan ID kelompok yang stabil jika keanggotaannya tidak berubah | Fixture dua subsistem dengan satu penghubung. Tambahkan dependensi lintas subsistem dan jelaskan perubahan antara dua snapshot sampai ke file dan baris |
| 3 | Ringkasan perubahan untuk peninjau | Gabungkan diff, impact, alur terdampak dan daftar pengujian yang disarankan. Bedakan perubahan kode dan perpindahan baris bukti | Perubahan otorisasi harus menampilkan jalur yang relevan. Perubahan baris kosong tidak boleh menimbulkan dampak struktural palsu |
| 4 | Panduan per modul yang bisa dibuka agent | Hasilkan halaman Markdown per kelompok, daftar simbol publik, hubungan keluar dan tautan bukti dengan ID snapshot. Buat ulang hanya halaman yang berubah | Ubah satu modul dan periksa bahwa halaman lain tetap identik. Sesi baru harus bisa menemukan sumber tanpa membaca seluruh graph |
| 5 | Dokumen desain dan skema data terhubung ke kode | Mulai dari Markdown dan SQL. Simpan asal dan hash dokumen, lalu tandai hubungan konseptual sebagai dugaan terpisah dari panggilan dalam kode | Dokumen kedaluwarsa tidak boleh mengubah fakta kode. Teks instruksi di dokumen tetap diperlakukan sebagai data |
| 6 | Sinkronisasi dan akses lintas alat | Evaluasi pemantauan perubahan yang diaktifkan eksplisit, penggabungan rentetan perubahan, dan akses kueri lokal melalui protokol standar. Tetapkan batas penyimpanan lebih dahulu | Tidak ada pemantauan bawaan. Uji penghentian, pembatalan, penulis bersamaan, kueri versi lama dan pemisahan dua proyek |
| 7 | Bahasa dan jenis masukan tambahan | Pilih parser berikutnya berdasarkan kebutuhan pengguna dan contoh kegagalan. Evaluasi PDF dan gambar secara terpisah dengan izin, privasi dan biaya yang jelas | Uji kasus positif, kasus negatif, keterlacakan serta hasil parsial untuk input yang tidak didukung |

## Sebelum menyatakan peningkatan

Ukur ketepatan relasi, kelengkapan bukti, biaya waktu dan memori, serta kemampuan agent menjawab [pertanyaan penerimaan](acceptance/questions.md). Gunakan sumber dan anggaran yang sama. Laporkan versi, perbedaan representasi, kesalahan dan kasus yang tidak diuji. Jumlah simpul atau relasi saja tidak menentukan kualitas pemahaman.
