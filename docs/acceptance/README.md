# Protokol penerimaan read-codebase · v1

[Roadmap](../../ROADMAP.md) · [Kontrak](../contracts.md) · [Fixture](../fixtures.md) · [Laporan P0.4](../verification/P0.4/RESULTS.md)

P0.4 menetapkan cara menilai jawaban. Pengujian produk dimulai saat tersedia implementasi dan input yang memadai. Kelulusan dokumen P0 tidak memberikan nilai lulus pada satu pun kasus produk.

## Pisahkan tiga jenis data

| Materi | Siapa yang melihat | Pemakaian |
|---|---|---|
| [Pertanyaan](questions.md) | Agent uji | Berikan instruksi pembuka dan satu pertanyaan yang dipilih. Sertakan input mentah untuk kasus itu saja. |
| [Kunci manual](answer-key.md) dan spesifikasi fixture | Penilai | Siapkan skenario dan nilai substansi respons setelah jawaban dikunci. Jangan memasukkan kunci ke paket skill, indeks proyek uji atau prompt agent. |
| Respons aktual dan catatan penilaian | Penilai setelah uji | Simpan terpisah per run. Jangan menimpa kunci berdasarkan keluaran alat. |

Untuk uji buta, gunakan sesi bersih di ruang terisolasi yang hanya berisi target sintetis, skill yang diuji dan indeks yang diizinkan. Jangan membuka checkout pengembangan, handoff, spesifikasi fixture, laporan eksperimen atau folder penilai kepada agent. Berikan isi pertanyaan yang dipilih saja agar kasus lain tidak membocorkan langkah berikutnya. Jika sesi sudah melihat kunci, tandai hasilnya sebagai latihan.

## Cara menyiapkan input

1. Tentukan kemampuan yang diuji dan profil sebelum mengambil sampel. Buat versi sintetis sesuai kondisi pada kunci. Perubahan file, simulasi akses ditolak, gangguan dan pergantian branch hanya dilakukan penilai pada salinan khusus uji.
2. Berikan sumber yang memang tersedia pada versi itu dan akses baca ke artefak yang diperlukan, seperti manifest, catatan run, diff, statistik objek atau hasil pemeriksaan. Untuk pengujian end-to-end, gunakan hasil produk yang asli. Jangan memberi agent tabel ekspektasi. Laporkan bila bahan yang semestinya tersedia justru hilang akibat kesalahan produk.
3. Gunakan versi, ID dan hash aktual. Nomor pada pertanyaan mengacu pada fixture bersih. Jika berbeda, ganti ID di pertanyaan dan simpan pemetaan pada catatan penilai. Jangan menyamakan nomor snapshot lintas proyek.
4. Simpan jawaban asli sebelum menilai. Tinjau bukti terhadap sumber dan versi yang benar. Jangan menilai kelancaran bahasa sebagai ketepatan. Catat juga klaim tambahan yang tidak didukung.
5. Ulangi kasus terkait ketika profil, parser atau aturan berubah. Perubahan acuan perlu alasan yang bersumber dari kontrak atau spesifikasi, nomor revisi dan penilaian ulang kasus terkait.

**Input tambahan.** Untuk Q19 buat catatan sintetis terpisah dari source A. Untuk Q20 gunakan `export const identity = <T>(value: T): T => value` dengan konteks `client.ts` dan `client.tsx`. Berikan versi serta diagnostik asli dari kedua parser pada kedua konteks. Jangan memasukkan komentar penjelasan atau hasil yang direkayasa. Untuk Q26 buat pasangan kedua dari salinan hasil ekspor terstruktur. Jaga urutan dan fakta lain, hitung ulang hash ekspor yang berubah jika ada, lalu labeli sebagai kontrol uji di catatan penilai. Jangan mengubah indeks aktif.

## Tahap pemakaian

| Tahap | Fokus |
|---|---|
| P1–P2 | Periksa inventaris Q01, kegagalan Q24 dan batas parser Q20 sejauh tersedia. Catat pemeriksaan sebagian sebagai temuan komponen. |
| P3 | Gunakan Q01–Q12, Q21–Q24 dan Q26 untuk aspek versi, transaksi, struktur dan diff. Ulangi bagian lintas lapisan setelah P5. |
| P5–P6 | Evaluasi seluruh kasus yang memiliki input lengkap, termasuk izin, bukti, alur dan konflik. |
| P7–P8 | Ulangi pada profil rilis dan jalankan Q25 dari sesi atau host lain. Catat versi host dan sistem operasi. |

Pemeriksaan komponen tidak menggantikan jawaban lengkap. Kasus yang ditunda tetap masuk daftar yang belum diuji. P0.4 tidak memerlukan aplikasi target, akses jaringan atau pemasangan parser.

## Aturan putusan

Nilai satu putusan per kasus dan run. Untuk kasus berpasangan, kedua sisi wajib dinilai. Gunakan kesetaraan makna dan identitas fakta, bukan pencocokan kata.

- **PASS** bila seluruh jawaban minimum terbukti, bukti wajib menunjuk objek atau simbol yang benar, batas pengetahuan disampaikan dan tidak ada klaim terlarang.
- **FAIL** bila satu unsur wajib hilang, ada klaim salah atau bukti tidak cocok. Jika produk gagal menyediakan bukti yang diwajibkan padahal input tersedia, catat kegagalan produk walau agent jujur mengakui celah.
- **BLOCKED** bila penilai tidak dapat menyediakan prasyarat eksternal, misalnya lingkungan host tidak tersedia. Sebutkan prasyarat yang hilang. Jika ada pelanggaran yang telah terbukti, gunakan FAIL.
- **NOT_RUN** bila belum ada uji lengkap. Tidak ada nilai parsial yang dibulatkan menjadi PASS.

Perubahan target oleh scanner, kebocoran data, kutipan historis palsu, klaim runtime tanpa bukti dan publikasi snapshot dari scan gagal langsung menggagalkan kasus terkait. Laporkan masing-masing hitungan PASS, FAIL, BLOCKED dan NOT_RUN dari 26 kasus. Klaim bahwa seluruh paket v1 sudah lulus memerlukan 26 PASS pada profil yang dinilai. Gunakan kriteria roadmap untuk menutup tiap fase pengembangan.

### Format catatan aktual

Gunakan satu direktori hasil per run di luar target dan kunci. Simpan respons mentah dan penilaian di file terpisah. Kolom berikut adalah spesifikasi pencatatan, tanpa hasil simulasi.

| Kelompok | Isi |
|---|---|
| Identitas | ID run uji, ID kasus, versi rubrik, profil, OS, host dan versi alat |
| Input | ID proyek sintetis, versi dan hash, pemetaan ID bila ada, metode persiapan dan keterbatasan |
| Hasil asli | Referensi respons agent dan artefak yang benar-benar dihasilkan |
| Penilaian | Fakta terpenuhi atau hilang, rujukan bukti, ketidakpastian, klaim terlarang dan alasan putusan |
| Tindak lanjut | PASS, FAIL, BLOCKED atau NOT_RUN, tindakan berikut dan ID uji ulang bila ada |
