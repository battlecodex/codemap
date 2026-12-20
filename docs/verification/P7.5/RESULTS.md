# P7.5 · Pilot privat read-only

20 Desember 2026 · **Lulus pada lingkungan lokal Windows** · [Roadmap](../../../ROADMAP.md) · [Handoff](../../../HANDOFF.md)

Pilot selesai melalui core lokal dengan profil deep. Proyek contoh tidak dijalankan dan tidak diubah. Identitas proyek, jalur, nama simbol, statistik proyek, hash, indeks, graph dan laporan tetap di lokasi data privat. Catatan ini hanya memuat prosedur, hasil pemeriksaan dan contoh sintetis.

## Pemeriksaan pada pilot

| Pemeriksaan | Hasil |
|---|---|
| Isolasi | Direktori data baru berada di luar target dan paket skill. Hook audit Python tidak mendeteksi percobaan tulis di luar direktori tersebut, operasi socket atau peluncuran proses oleh scanner |
| Konsistensi masukan | Daftar dan hash berkas yang lolos filter, waktu modifikasi, profil inventaris dan identitas Git yang tersedia cocok sebelum dan sesudah pilot |
| Pembacaan dan pembaruan | Pembacaan deep berhasil. Update tanpa perubahan mempertahankan induk yang tepat, memakai ulang seluruh hasil parsing dan menghasilkan hash manifest, profil serta graph yang sama |
| Riwayat | Diff dua versi berhasil. Pembacaan historis tidak menggeser versi aktif. Payload graph identik tersimpan sekali |
| Pemeriksaan indeks | SQLite lolos pemeriksaan integritas. Bukti berstatus current saat diverifikasi, tanpa perubahan cakupan atau bukti usang. Indeks dapat dipakai ulang |
| Ekspor | Digest graph JSON cocok dengan digest tersimpan. Laporan awal, diagram arsitektur, ringkasan lapisan dan viewer dapat dibuka lokal |
| Viewer | Chrome headless offline berhasil berpindah antara graph dan daftar serta mencari modul. Tidak teramati permintaan eksternal atau error halaman |

Hasil ini terbatas pada berkas dalam cakupan. Berkas yang dikecualikan tidak dibaca untuk membuktikan kesamaan isinya. Hook Python hanya mengamati peristiwa yang dilaporkan interpreter. Perbandingan sebelum dan sesudah tidak menjamin deteksi perubahan sementara yang dikembalikan persis. Analisis statis masih memiliki referensi yang tidak terselesaikan. Kebenaran perilaku runtime dan kelengkapan semua alur belum diuji. Semua simulasi perubahan berlangsung pada fixture sintetis.

## Koreksi parser TSX

Pemeriksaan awal menemukan kegagalan parsing. [Tes sintetis](../../../tests/test_structural.py) mereproduksi kesalahan pada ampersand literal di teks JSX dan parameter URL dalam atribut berkutip. [Ekstraktor TypeScript](../../../skills/read-codebase/scripts/typescript_structure.py) hanya mencoba ulang bila semua kesalahan merupakan fragmen literal yang dikenali dalam TSX. Parser memeriksa salinan byte sementara dengan substitusi selebar satu byte. Seluruh hasil parsing kedua harus bebas kesalahan. Ekstraksi tetap memakai pohon asli dan mengabaikan fragmen literal yang ditandai sebagai error. Hash, posisi baris dan nilai atribut tetap mengacu pada sumber asli.

Kasus positif gagal sebelum koreksi, kemudian lulus beserta pembuktian lokasi panggilan dan pemakaian cache. Ekspresi rusak, JSX tidak tertutup dan kesalahan TypeScript biasa tetap menahan publikasi graph. Ini perbaikan terbatas untuk bentuk yang diuji. Parser tidak berfungsi sebagai pemeriksa tipe.

## Menjalankan ulang

[Alat pilot](pilot.py) ditujukan untuk pengembangan lokal. Gunakan lingkungan parser proyek dan hanya target yang diizinkan. Berikan direktori output baru di bawah induk yang sudah ada, di luar target dan paket skill. Contoh PowerShell ini mengharuskan `$target` diisi sebelumnya dengan path absolut yang diizinkan. Hasil perintah pilot dan seluruh direktori datanya bersifat privat. Hindari menyimpan stdout dalam log publik.

```powershell
.venv\Scripts\python.exe -I -B -m unittest discover -s tests -p test_pilot.py -v
.venv\Scripts\python.exe -I -B -m unittest discover -s tests -p test_structural.py -k ampersand -v
.venv\Scripts\python.exe -I -B -m unittest discover -s tests
```

Untuk pilot privat gunakan induk data lokal yang sudah diperiksa dan dikecualikan dari Git. Jalankan dari root pengembangan.

```powershell
$dest = Join-Path $PWD ('.example-data/pilot-' + [guid]::NewGuid().ToString('N'))
.venv\Scripts\python.exe -I -B docs/verification/P7.5/pilot.py --root $target --output $dest
```

Alat menjalankan dispatcher CLI dengan permintaan tetap. Setiap run memakai output baru, lalu memeriksa dua versi dalam indeks yang sama. Setelah pilot, gunakan lokasi data yang sama untuk membuka riwayat melalui CLI. Pemeriksaan tambahan digest ekspor dan Chrome offline dilakukan terpisah. Pada percobaan browser pertama, penguji mencari elemen graph setelah berpindah ke daftar. Uji ulang dengan pemilih baris daftar berhasil. Tidak ada perubahan pada viewer.

## Regresi dan kelanjutan

[Uji alat pilot](../../../tests/test_pilot.py) mencakup isolasi, kontrol positif pemblokiran, pembacaan ulang dan diagnostik input rusak. Tes awal gagal sebelum alat tersedia. Setelah implementasi, regresi 29 modul selesai dalam 199,09 detik dengan tiga proses paralel. Dari 284 tes, 283 lulus, 0 gagal dan satu tes symlink file dilewati karena hak Windows tidak tersedia. Perintah di atas adalah padanan berurutan. Validasi Skill Creator lulus.

Kredensial OpenRouter tidak tersedia. Tidak ada penilaian Jev atau model pengganti. Tidak ada isi proyek yang dikirim ke penyedia tambahan. Target percepatan P7.3 dan verifikasi symlink file asli P7.4 tetap terbuka. P8.1 melanjutkan pengemasan sumber skill dan adapter per host.
