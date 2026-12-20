# Versi, migrasi dan rollback

[Changelog](../CHANGELOG.md) · [Kontrak](contracts.md) · [Installer](host-adapters.md) · [Latihan pemulihan](verification/P9.3/check_restore.py)

## Yang berubah secara terpisah

| Penanda | Saat ini | Batas kompatibilitas |
|---|---|---|
| Rilis aplikasi | Unreleased | P9.3 adalah tahap pengembangan. Saat merilis, catat nomor `MAJOR.MINOR.PATCH`, tanggal, perubahan, kombinasi yang diuji dan checksum paket. Naikkan major untuk perubahan kontrak yang memutus kompatibilitas, minor untuk fitur kompatibel dan patch untuk perbaikan kompatibel |
| JSON CLI dan ekspor graph | `schema=1` | Konsumen memeriksa skema sebelum membaca payload. Field opsional baru boleh diabaikan. Perubahan arti, penghapusan atau perubahan tipe field wajib membutuhkan skema baru. Markdown, HTML dan ekspor JSON tidak dapat diimpor sebagai indeks |
| SQLite dan snapshot | `identity.version=1` dan `metadata.schema=1` | [Store](../skills/read-codebase/scripts/snapshot_store.py) memeriksa identitas, checksum dan rantai induk. Header v1 lama tanpa `run_hash` masih bisa dibaca. Skema header asing menghasilkan `UNSUPPORTED_SCHEMA` saat diperiksa. Versi identitas SQLite yang berbeda saat ini menghasilkan `INDEX_CORRUPT` |
| Profil analisis dan cache | `config_hash` per snapshot | Perubahan parser, versi Python, resolver, kedalaman atau cakupan bisa memaksa pembacaan penuh. `CACHE_INVALID` memicu pembuatan ulang cache. `LIMITED_COMPARISON` membatasi kesimpulan diff. Pertahankan bukti di versi asal |
| Paket dan instalasi | `manifest.json` dan `.read-codebase-install.json` berskema 1 | [Builder](../adapters/build_packages.py) dan [installer](../adapters/install.py) memeriksa isi paket dan berkas terkelola. Installer tidak mengurutkan versi rilis. Skema masing-masing harus ditinjau terpisah bila perilaku atau format berubah |

ID seperti `S001` hanya bermakna dalam satu indeks proyek. Dua salinan yang menerima update terpisah dapat memiliki ID yang sama dengan isi berbeda. Catat lokasi data privat, proyek, lane, ID, parent, `config_hash`, `manifest_hash` dan `graph_hash` sebelum berpindah. Bandingkan hash dan riwayat, jangan menggabungkan direktori.

## Upgrade v1 tanpa mengubah riwayat asli

P9.3 mempertahankan format v1. Belum ada perintah migrasi atau downgrade indeks. Jalankan perintah dari checkout tepercaya dengan Python 3.12 dan parser yang sesuai. Ganti placeholder dengan path absolut. Pertahankan lokasi root kode yang sama sepanjang proses.

1. Hentikan sesi dan otomatisasi lain yang memakai indeks. Dengan versi lama, catat `status`, `history` dan `show` untuk setiap ID yang ingin dipertahankan. Saat `BUSY` tunggu. Jika ada `RECOVERY_REQUIRED`, ikuti [pemulihan jurnal](../skills/read-codebase/references/history.md) dengan versi yang menulisnya sebelum melanjutkan. Jika ada error integritas, hentikan perpindahan dan simpan seluruh folder untuk pemeriksaan.
2. Setelah semua koneksi ditutup, salin seluruh `<data>/<project-id>/` ke lokasi cadangan privat di luar proyek. Pertahankan nama folder, database, file pendamping, laporan dan ekspor bersama. Periksa daftar file dan hash salinan. Simpan checkout, paket, profil host dan versi parser lama secara terpisah. Jangan menjalankan CLI pada cadangan induk.
3. Buat salinan kerja dari cadangan ke `<trial>/<project-id>/` di direktori baru. Arahkan `--output` ke **induk** `<trial>`. Gunakan CLI baru untuk mengulang pemeriksaan di bawah. Ganti S001 dengan setiap ID historis yang ingin dipertahankan, termasuk head setiap lane. Periksa kesamaan data dengan langkah 1 sebelum mencoba update.

```sh
python -I -B skills/read-codebase/scripts/read_codebase.py --root "<project>" --output "<trial>" --request "/read-codebase status"
python -I -B skills/read-codebase/scripts/read_codebase.py --root "<project>" --output "<trial>" --request "/read-codebase history"
python -I -B skills/read-codebase/scripts/read_codebase.py --root "<project>" --output "<trial>" --request "/read-codebase show S001"
```

4. Hanya pada salinan kerja, coba `update` jika perlu. Periksa parent, hasil `show` lama dan `diff` dengan ID baru. `verify` memeriksa kesegaran terhadap kode saat ini. Bukti lama bisa berbeda bila sumber berubah. Bila pemeriksaan berhasil, pilih satu direktori aktif untuk semua agen. Pertahankan cadangan dan riwayat awal sampai pemilik menyatakan keduanya tidak diperlukan.

## Kembali ke versi lama

- **Data.** Hentikan semua akses. Sisihkan salinan yang gagal atau sudah mendapat update baru. Gunakan checkout lama dengan salinan baru dari cadangan dan `--output` eksplisit. Cocokkan `status`, `history` dan `show` seperti di atas sebelum membuka akses. Snapshot setelah waktu cadangan tetap berada di direktori yang disisihkan. Pemulihan tidak mengembalikan file source.
- **Skill.** Gunakan installer dari checkout lama beserta ZIP yang dibuat dari checkout itu. Untuk instalasi terkelola yang masih kompatibel, pratinjau `upgrade` sesuai [petunjuk host](host-adapters.md#instalasi-terkelola). Tinjau profil, host dan hasil sebelum mengulang dengan `--apply`. Jika receipt tidak dikenali, ada perubahan lokal atau folder transaksi tertinggal, hentikan dan amankan profil. Jangan menimpa folder secara manual. Instalasi skill terpisah dari data.
- **Jurnal.** `--recover` menangani rollback transaksi SQLite yang terputus dan memeriksa header beserta objek aktif. Perintah ini tidak memilih snapshot lama sebagai head, mengonversi skema, atau memperbaiki indeks rusak. Jangan mengedit pointer, menghapus jurnal atau mengganti nomor skema secara manual.

## Syarat migrasi format mendatang

Sebelum merilis perubahan format yang tidak kompatibel, dokumentasikan versi asal dan tujuan, kebutuhan ruang, alat konversi eksplisit dan kombinasi pembaca yang didukung. Gunakan input yang dipertahankan dan tujuan baru. Tolak versi asing sebelum publikasi. Verifikasi jumlah versi, parent per lane, pointer aktif, referensi objek, hash bukti dan hasil kueri historis. Bila serialisasi berubah, catat pemetaan hash dan periksa kesetaraan fakta. Uji interupsi, disk penuh, input rusak dan rollback dari cadangan. Tanpa konverter yang teruji, gunakan pembaca asal untuk riwayat lama dan direktori baru untuk baseline terpisah.
