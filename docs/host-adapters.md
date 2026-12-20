# Paket read-codebase untuk enam host

P8.1 menyediakan ZIP per host untuk pengujian lokal. Setiap ZIP memuat satu skill mandiri. [Pembuat paket](../adapters/build_packages.py) tidak memasang skill, mengubah konfigurasi host, mengunduh dependensi, atau membaca proyek yang akan dianalisis.

## Pilih paket

Lokasi di bawah mengikuti direktori pengguna default. Isi ZIP memakai path relatif dari home, tanpa awalan `~/`. Gunakan satu paket sesuai klien. Gunakan [instalasi terkelola](#instalasi-terkelola) untuk mendukung upgrade dan uninstall. Untuk inspeksi manual, ekstrak ke direktori sementara yang kosong. Jangan mengekstrak langsung ke proyek yang akan dibaca. Periksa direktori aktif bila menggunakan profil atau konfigurasi khusus.

| Host dan acuan resmi | Nama ZIP | Folder skill di dalam ZIP | Contoh pemanggilan yang dituju |
|---|---|---|---|
| [Claude Code](https://code.claude.com/docs/en/skills) | `read-codebase-claude-code.zip` | `.claude/skills/read-codebase/` | `/read-codebase update` |
| [Codex](https://developers.openai.com/codex/skills/) | `read-codebase-codex.zip` | `.agents/skills/read-codebase/` | `$read-codebase update` |
| [Antigravity](https://antigravity.google/docs/skills/) | `read-codebase-antigravity.zip` | `.gemini/config/skills/read-codebase/` | `/read-codebase update` |
| [Kiro](https://kiro.dev/docs/skills/) | `read-codebase-kiro.zip` | `.kiro/skills/read-codebase/` | `/read-codebase update` |
| [OpenCode](https://opencode.ai/docs/skills/) | `read-codebase-opencode.zip` | `.config/opencode/skills/read-codebase/` | `/read-codebase update` |
| [Hermes Agent dari Nous Research](https://hermesagent.com/docs/user-guide/features/skills) | `read-codebase-hermes.zip` | `.hermes/skills/read-codebase/` | `/read-codebase update` |

- Claude Code dapat mengganti `${CLAUDE_SKILL_DIR}` dengan lokasi pemasangan. Jangan menjalankan argumen pengguna sebagai shell. [Panduan Claude Code](https://code.claude.com/docs/en/skills)
- Codex memakai metadata tambahan [agents/openai.yaml](../skills/read-codebase/agents/openai.yaml). Untuk pemilihan eksplisit gunakan nama dengan awalan dolar atau pemilih skill. [Panduan Codex](https://developers.openai.com/codex/skills/)
- Pada Antigravity, gunakan klien lokal dengan akses ke proyek dan interpreter. Ketersediaan skill lokal tidak menjamin ketersediaannya dalam sesi remote. [Panduan Antigravity](https://antigravity.google/docs/skills/)
- Pada Kiro, sertakan argumen sebagai teks sesudah nama skill. Adapter tidak mengandalkan substitusi placeholder khusus CLI. [Panduan Kiro](https://kiro.dev/docs/skills/)
- OpenCode juga memerlukan [berkas command](../adapters/opencode.md) di `.config/opencode/commands/read-codebase.md` untuk jalur slash yang disediakan paket. Template mengarahkan agen ke skill dengan ID `read-codebase` dan meneruskan `$ARGUMENTS` sebagai data. Jika sudah ada command bernama sama, pertahankan command itu dan pilih skill secara eksplisit. [Dokumentasi command](https://opencode.ai/docs/commands/)
- Untuk Hermes pilih profil yang menyediakan folder skill dan terminal yang dapat mengakses proyek tersebut. Paket tidak mengubah pengaturan kepercayaan repositori. [Panduan Hermes](https://hermesagent.com/docs/user-guide/features/skills)

Beberapa klien juga menemukan skill di lokasi kompatibilitas seperti `.agents/skills`. Pastikan klien memilih folder yang diharapkan agar tidak memakai adapter milik host lain. Semua paket hanya menargetkan nama lengkap. Alias pendek `/read` dan `/update` tidak didaftarkan. Bila host tidak dapat menjalankan helper, jelaskan batasnya dan jangan melaporkan snapshot baru. Matriks uji klien berada di [roadmap](../ROADMAP.md#p8--distribusi-dan-kompatibilitas).

## Instalasi terkelola

Gunakan [installer](../adapters/install.py) dari checkout tepercaya dengan Python 3.12. Ia memeriksa ZIP dan SHA-256 terhadap build lokal dari sumber yang sama. Buat ulang paket bila berkas sumber, akhir baris atau lingkungan kompresi berubah. Direktori paket bawaan adalah `dist`. Gunakan `--dist` untuk folder lain. Program memerlukan `--home` absolut yang sudah ada. Ia tidak memilih profil aktif secara otomatis.

Contoh berikut menggunakan profil simulasi kosong di dalam ruang kerja. Pilih salah satu ID `claude-code`, `codex`, `antigravity`, `kiro`, `opencode` atau `hermes`. Jalankan tiap langkah secara terpisah. Periksa JSON sebelum melanjutkan.

```powershell
$demo = New-Item -ItemType Directory -Path (Join-Path (Get-Location) ("P82-demo-" + (New-Guid)))
$target = @('--host', 'codex', '--home', $demo.FullName)
python -I -B adapters/install.py install @target
python -I -B adapters/install.py install @target --apply
python -I -B adapters/install.py install @target
```

Tanpa `--apply` installer hanya memeriksa dan menampilkan rencana. Keluaran menyebutkan `action`, `changed`, lokasi relatif `skill` dan `command`, serta `trigger` yang dipakai saat alias bentrok. Pada contoh di atas hasilnya berturut-turut `install` tanpa perubahan, `install` dengan perubahan dan `unchanged`. Kode keluar 0 menunjukkan operasi selesai atau tidak diperlukan perubahan. Jika kode keluar berbeda, periksa hasil sebelum meneruskan.

- Untuk versi baru, jalankan installer dari checkout baru dengan ZIP yang sesuai. Pratinjau dengan `python -I -B adapters/install.py upgrade @target --dist $newDist` setelah mengisi `$newDist` dengan folder build baru. Tambahkan `--apply` untuk memasang. Perbandingan memakai isi berkas. Urutan versi rilis belum diperiksa.
- Untuk melepas paket, jalankan `python -I -B adapters/install.py uninstall @target` lalu ulangi dengan `--apply` bila sesuai. ZIP tidak diperlukan. Folder induk bersama dibiarkan, termasuk yang kosong. Simpan data snapshot di luar direktori skill dan proyek. Gunakan lagi lokasi data yang sama setelah pemasangan ulang.
- Jangan menjalankan proses lain yang menulis ke tujuan secara bersamaan. Jangan letakkan proyek, konfigurasi pribadi atau hasil analisis di dalam direktori skill. `.read-codebase-install.json` di folder skill mencatat hash berkas yang dikelola, termasuk command terpisah milik OpenCode. Simpan catatan ini apa adanya. Ini adalah alat deteksi perubahan lokal, bukan bukti identitas penerbit.

### Jika ada konflik

| Hasil | Tindakan |
|---|---|
| `unmanaged_destination` atau `command_conflict` | Pertahankan skill atau command yang sudah ada. Periksa pemilik dan sumbernya. Gunakan profil simulasi lain untuk menguji paket. Ekstraksi manual tidak dianggap instalasi terkelola. |
| `local_changes` | Ada perubahan, berkas hilang, tambahan atau catatan rusak. Amankan salinan lokal dan periksa perbedaannya sebelum memulihkan versi terkelola. Tidak ada opsi paksa. |
| `upgrade_required` atau `install_required` | Pratinjau aksi yang sesuai dengan kondisi pemasangan. |
| `unverified_package` | Periksa asal checkout dan buat ulang ZIP ke folder baru. |
| `invalid_home`, `linked_path`, `unsafe_file` atau `blocked_parent` | Periksa lokasi profil dan komponen path. Gunakan direktori biasa tanpa pengalihan atau hardlink. |
| `recovery_required` atau `io_error` | Hentikan penulisan. Periksa apakah proses lain masih aktif. Bila ada `.read-codebase-<host>.txn` di profil, amankan salinan folder itu dan tujuan. Bandingkan isi `backup`, `stage` dan tujuan sebelum memulihkan secara manual. Jangan menghapus transaksi yang belum diperiksa. |

Installer hanya mengelola tujuan pada tabel host. Perintah pengguna `/read` dan `/update` tetap milik pengguna. Pakai pemicu lengkap pada tabel. Bila command utama OpenCode sudah dipakai, installer menghentikan seluruh pemasangan. Pemilihan skill secara eksplisit hanya berlaku bila skill yang sesuai memang sudah tersedia.

[Hasil P8.2](verification/P8.2/RESULTS.md) mencakup pengujian di profil simulasi. [Hasil P8.3](verification/P8.3/RESULTS.md) membedakan pemuatan skill, eksekusi tool dan skenario berbagi riwayat yang sudah diperiksa untuk setiap klien.

## Kontrak pemanggilan

1. Tentukan satu root yang dipilih pengguna. Jika ambigu, hentikan sebelum membuka indeks dan laporkan `AMBIGUOUS_ROOT`. Gunakan direktori data eksternal yang konsisten untuk melanjutkan riwayat.
2. Gunakan Python 3.12 dengan SQLite. Analisis TS dan TSX membutuhkan [versi parser yang dipatok](../skills/read-codebase/scripts/requirements-structural.txt) dalam lingkungan terpisah. ZIP tidak menyertakan interpreter atau wheel. Tanpa parser tersebut, jangan menurunkan profil secara diam-diam.
3. Berikan input UTF-8 ke `scripts/host_request.py` melalui stdin lalu tutup stream. Kirim nama pemicu lengkap dengan argumennya atau hanya argumen yang telah dirutekan host. Bila pengguna secara eksplisit meminta skill tanpa aksi, kirim nama pemicu lengkap. Stream kosong dianggap kesalahan untuk mencegah pembuatan snapshot tak sengaja.
4. Adapter menambahkan pemicu host untuk input seperti `update` atau `ask "Siapa yang memanggil load?" --at S001` lalu memanggil [parser CLI bersama](../skills/read-codebase/scripts/read_codebase.py). Batas permintaan lengkap 65.536 byte. Gunakan argumen proses terpisah untuk `--root`, `--output`, `--profile`, `--check`, `--format` dan opsi ekspor. Jangan meneruskan `--request` kedua atau menyisipkan input pengguna ke shell.
5. Tampilkan status dan diagnostik apa adanya. Kode keluar 0 berarti berhasil, 2 berarti hasil parsial dan 1 berarti gagal. Bedakan pembacaan inventaris default dari `read` dengan flag `--profile structural` dan permintaan `deep`. Periksa [kontrak](contracts.md) sebelum menambah operasi baru.

### Contoh tanpa menulis snapshot

Setelah mengekstrak ZIP Codex ke folder sementara, set `$stage` ke folder tersebut, `$project` ke proyek sintetis dan `$data` ke direktori data di luar proyek. Perintah PowerShell berikut memakai input tetap dan hanya memeriksa rute serta path. Sesuaikan folder dan pemicu dari tabel untuk host lain.

```powershell
$adapter = Join-Path $stage '.agents/skills/read-codebase/scripts/host_request.py'
'$read-codebase update' | python -I -B $adapter --root $project --output $data --check
```

Harapkan `operation=preflight`, `action=update` dan `executed=false`. Untuk teks dinamis, gunakan API proses dengan daftar argumen serta stdin UTF-8. Perlakukan output sebagai privat.

## Membuat ulang

Jalankan dari root pengembangan. Pembuatan paket hanya membutuhkan pustaka standar Python.

```powershell
python -I -B adapters/build_packages.py
```

Folder `dist` harus baru. Jika sudah ada, pilih tujuan berbeda dengan `--output` dan pastikan induknya tersedia. [Daftar isi paket](../adapters/build_packages.py) hanya memasukkan helper, aset, referensi, [lisensi MIT](../LICENSE), [pemberitahuan dependensi](../THIRD_PARTY_NOTICES.txt) dan metadata yang ditentukan. Manifest memuat nama ZIP, SHA-256, pemicu, lokasi skill dan lokasi command bila ada. Cocokkan hasil dengan `Get-FileHash -Algorithm SHA256` dan manifest dari sumber tepercaya. Hash hanya menguji kesamaan byte. Periksa [audit paket](verification/P9.3/RESULTS.md) dan [prosedur rollback](versioning.md) sebelum mengganti versi.

[Sumber instruksi](../skills/read-codebase/SKILL.md) dapat digunakan langsung melalui CLI tanpa adapter. Edit sumber dan referensi itu sekali. Edit [template penerima input](../adapters/host_request.py) atau pemetaan host di pembuat paket bila perlu. Jangan mengedit ZIP sebagai sumber. [Verifikasi P8.1](verification/P8.1/RESULTS.md) menjelaskan apa yang sudah dan belum diuji.
