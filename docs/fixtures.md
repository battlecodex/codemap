# Fixture sintetis · P0.2

[Kontrak v1](contracts.md) · [Matriks H01–H12](../ROADMAP.md) · [Bukti review](verification/P0.2/RESULTS.md)

[Pemeriksa P3.5](verification/P3.5/check_phase.py) menjalankan H01–H12 untuk riwayat dan graph statis. Lihat [bukti dan batas pengujian](verification/P3.5/RESULTS.md) sebelum menggunakan hasil H02 sebagai acuan P5. Pemeriksaan deklarasi API di sini khusus untuk fixture tiket.

Dokumen ini adalah spesifikasi input dan hasil yang diharapkan. [Sumber tiket sintetis A–C](../tests/ticket_fixture.py) dipakai oleh [tes linimasa P3.3](verification/P3.3/check_timeline.py) dan [uji kesetaraan P3.4](verification/P3.4/RESULTS.md). Scanner membaca fixture secara statis tanpa menjalankan aplikasinya. Contoh M pada kontrak digunakan untuk memeriksa format. ID snapshot lokal pada kedua contoh tidak saling merujuk.

## 1. Persiapan

Gunakan direktori fixture baru di area pengembangan, nama berspasi dan tanpa Git kecuali H09. Pisahkan lokasi indeks dari target. Hanya pembuat fixture boleh mengubah salinan sintetis di antara run. Pindai dengan akses baca saja. Jangan menyalin kode, riwayat, nama akun atau data produksi. Untuk setiap skenario terpisah, mulai dengan indeks kosong dan ruang proyek berbeda.

**Kondisi tetap.** Proyek `P-tickets` memakai lane `local`, profil sama pada A–C dan tidak memuat kredensial. Base URL sintetis `https://tickets.invalid` terikat ke layanan `tickets` melalui konfigurasi lokal literal. Nama ini hanya label dalam source. Tidak ada panggilan jaringan. Routing tidak memakai rewrite. Gunakan satu router dengan prefix `/tickets` dan metode GET pada suffix kosong. Perbandingan struktur mengabaikan posisi baris, sedangkan perubahan bukti tetap tercatat.

## 2. Versi A · Daftar tiket

Buat lima file sumber berikut ketika fase implementasi fixture dimulai. Kolom bukti memberi anchor simbol untuk menghindari ketergantungan pada nomor baris sebelum source ditulis.

| Path sintetis | Deklarasi dan perilaku wajib |
|---|---|
| `web/Board.tsx` | `Board` memanggil `loadTickets` saat dibuka, menampilkan `response.items`. Jika respons 401, tampilkan permintaan masuk dan jangan tampilkan daftar |
| `web/client.ts` | `loadTickets` mengirim GET ke base URL literal ditambah `/tickets`. Teruskan status 401 ke UI |
| `service/app.py` | Registrasi router tiket untuk layanan `tickets`, tanpa tambahan prefix |
| `service/routes.py` | `list_tickets` dilindungi `require_user`. Tolak pengguna anonim dengan 401 sebelum membaca data. Ambil daftar lewat `fetch_rows`. Admin mendapat semua baris, anggota hanya baris dengan owner yang sama. Role lain mendapat daftar kosong. Respons sukses berupa objek dengan field `items` |
| `service/store.py` | `fetch_rows` membaca tabel sintetis `tickets`. Tidak ada operasi tulis atau panggilan eksternal |

Gunakan dua record buatan `T1` milik `U1` dan `T2` milik `U2`. Untuk pemeriksaan cabang, admin melihat keduanya, anggota U1 hanya T1, role lain mendapat daftar kosong, anonim mendapat 401. Ini perilaku yang dirancang. Verifikasi runtime memerlukan tes tersendiri di lingkungan fixture yang diizinkan.

| Fakta | Hubungan wajib | Bukti minimum |
|---|---|---|
| F01 | Board → calls → loadTickets | Lokasi panggilan dan resolusi import |
| F02 | loadTickets → requests → tickets GET /tickets | Metode, origin literal, path dan pemetaan layanan |
| F03 | list_tickets → handles → tickets GET /tickets | Registrasi router, prefix dan dekorator handler |
| F04 | require_user → guards → list_tickets | Dependency auth dan penolakan anonim |
| F05 | list_tickets → calls → fetch_rows | Call site dan deklarasi |
| F06 | fetch_rows → reads → tabel tickets | Operasi baca data |
| F07 | list_tickets melakukan filter role secara inline | Percabangan admin, anggota dan role lain |
| F08 | Board membaca field items | Akses properti di UI dan bentuk respons handler |

Hubungan F02 yang disambungkan melalui konfigurasi lintas file diberi status INFERRED dengan alasan bila target tidak terbukti eksplisit. F07 dan F08 adalah fakta alur atau kontrak, tidak perlu memaksakan jenis edge baru. Arah traversal dari endpoint ke handler dapat melewati kebalikan edge handles. Jangan mengubah arah fakta yang disimpan.

**Dilarang pada A** mengklaim ada operasi writes, modul policy, event audit, worker atau bukti runtime. Jangan menyimpulkan 401 telah membaca database, semua pengguna mendapat data yang sama, atau setiap import adalah panggilan fungsi.

## 3. Versi B · Ekstraksi kebijakan

Mulai dari A. Tambah `service/policy.py` yang mendefinisikan `visible_rows(user, rows)`. Di `service/routes.py` pindahkan seluruh percabangan F07 ke fungsi itu dan panggil setelah fetch_rows. Pertahankan auth, urutan baca, respons dan file lain.

- F01–F06 dan F08 tetap berlaku. F07 kini terbukti di policy. Tambah F09 berupa list_tickets → calls → visible_rows beserta import modul.
- Bukti filter harus menunjuk ke policy. Jangan mempertahankan versi inline sebagai logika aktif di handler. Perpindahan implementasi tidak berarti endpoint atau response berubah.
- Hasil izin dirancang sama. Analisis statis tidak membuktikan ekuivalensi runtime.

## 4. Versi C · Event audit

Mulai dari B. Di `service/routes.py` tambahkan pemanggilan publisher setelah filter berhasil dan sebelum mengembalikan daftar. Tambahkan `service/events.py` dengan publisher `emit_audit` yang menerbitkan topik tetap `tickets.listed` dan `worker/audit.py` dengan deklarasi consumer `record_audit` untuk topik sama. Tidak ada perubahan di UI, policy atau metode HTTP.

- Pertahankan fakta B. Tambah F10 berupa list_tickets → calls → emit_audit, F11 berupa emit_audit → publishes → tickets.listed dan F12 berupa record_audit → consumes → tickets.listed.
- Consumer adalah batas proses baru. Jangan melaporkan pemanggilan langsung dari handler ke consumer, pengiriman sukses, jumlah retry, waktu eksekusi, efek persisten atau jaminan sekali kirim. Tidak ada broker aktif dalam fixture.
- Jalur anonim tetap berhenti sebelum query dan publish. Fitur audit baru tidak membuktikan adanya kontrak HTTP baru.

## 5. Urutan kontrol H01–H04

Untuk urutan ini saja gunakan indeks yang sama. S004 membaca input C lagi. Jumlah file mengacu ke profil yang mencakup semua file sintetis pada tabel di atas.

```json
[
  {"case":"H01","input":"A","requested":"read","actual":"full","snapshot":"S001","parent":null,"files":5,"added":[],"modified":[]},
  {"case":"H02","input":"B","requested":"update","actual":"incremental","snapshot":"S002","parent":"S001","files":6,"added":["service/policy.py"],"modified":["service/routes.py"]},
  {"case":"H03","input":"C","requested":"read","actual":"full","snapshot":"S003","parent":"S002","files":8,"added":["service/events.py","worker/audit.py"],"modified":["service/routes.py"]},
  {"case":"H04","input":"C","requested":"update","actual":"reuse","snapshot":"S004","parent":"S003","files":8,"added":[],"modified":[]}
]
```

H01 adalah baseline sehingga daftar perubahan kosong. H02 mengasumsikan resolver dapat membatasi dampak dan cache sehat. Pada implementasi awal yang hanya mengenal import, catat fakta HTTP dan data sebagai belum didukung. Ulangi setelah P5, jangan menandai fitur lintas lapisan lulus pada P3.

| Perbandingan | File | Struktur dan alur yang diharapkan | Kontrak HTTP |
|---|---|---|---|
| A→B | +1, ubah 1 | Tambah policy, F09 dan perpindahan F07. Tidak ada worker | Tetap |
| B→C | +2, ubah 1 | Tambah publisher, topik, consumer dan F10–F12. Policy bukan penambahan baru | Tetap |
| A→C | +3, ubah 1 | Gabungan kedua perubahan. Hitung routes.py satu kali dan tampilkan batas proses baru | Tetap |
| C→C | +0, ubah 0 | Tidak ada perubahan. ID snapshot berbeda dengan hash manifest dan graph sama | Tetap |
| C→A | Hapus 3, ubah 1 | Hapus jalur event dan policy, kembalikan filter inline | Tetap |

**Kontrol positif perubahan kontrak.** Pada salinan baru A, ubah hanya nama field respons handler dari `items` ke `results`. Biarkan UI membaca items. Diff wajib melaporkan perubahan kontrak dan kandidat dampak pada Board dengan bukti kedua sisi. Endpoint tetap. Kegagalan UI belum terbukti saat runtime.

## 6. Skenario independen

| ID | Perubahan terkendali | Pemeriksaan yang menentukan hasil |
|---|---|---|
| H05 | Di A ganti nama field `items` dengan `other` di handler saja, pulihkan mtime dan pertahankan ukuran | Hash berbeda, perubahan kontrak ditemukan dan UI terdaftar sebagai kandidat dampak |
| H06 | Pindahkan store.py ke repo.py dengan isi identik dan sesuaikan import. Hapus repo.py tanpa mengubah import, lalu buat lagi | Rename unik terdeteksi, penghapusan membuat unresolved tanpa dangling edge, pembuatan ulang memulihkan hubungan. Bukti lama tidak membuka teks baru yang berbeda |
| H07 | Ubah profil resolver, pertahankan file A | Full read dengan alasan PROFILE_CHANGED. Old/new berbeda profil, diff limited dengan dimensi yang tidak dapat dinilai bernilai null. Jangan laporkan perubahan arsitektur karena pergantian parser |
| H08 | Setelah A, simulasi putus saat staging B sebelum commit | S001 tetap aktif dan dapat dibaca. Staging tidak terlihat di history. Update ulang dapat pulih tanpa versi sukses ganda |
| H09 | Dalam fixture Git terisolasi, mulai dari commit A. Ubah routes.py dan tambahkan policy.py tanpa commit, lalu uji perpindahan branch dengan keadaan kerja yang sudah diamankan di fixture | B terbaca meski HEAD tetap. Lane baru tanpa baseline mendapat parent null. Kembali ke lane lama menemukan pointer lama. ID proyek tetap |
| H10 | Uji terpisah perubahan ignore untuk store.py dan kegagalan akses ke store.py | Ignore baru menghasilkan profil berbeda dan limited diff. Akses ditolak pada satu file wajib menghasilkan partial tanpa snapshot. Keduanya tidak mengklaim delete |
| H11 | Jalankan A→B→A dengan mengembalikan byte awal | Diff dua ujung kosong, history tetap memiliki dua peristiwa perubahan |
| H12 | Pada A tambahkan import helper yang belum ada, lalu buat helper dengan import balik ke routes | Tahap pertama mencatat unresolved. Tahap kedua menyelesaikan import lama tanpa mengubah routes lagi. Traversal siklus berhenti |

### Uji negatif lintas layanan

Pada salinan A tambahkan layanan `archive` yang juga mendaftarkan `GET /tickets` di origin `https://archive.invalid`. Kedua endpoint wajib punya ID berbeda. Saat client tetap memakai origin tickets, F02 tidak boleh mengarah ke archive. Kemudian ganti origin dengan nilai dinamis yang tidak dapat diketahui. Pertahankan dua deklarasi endpoint, simpan permintaan sebagai unresolved dengan bukti call site dan alasan origin tidak diketahui. Jangan memilih endpoint pertama berdasarkan urutan file.

### Uji kesetaraan dan isolasi

1. Bandingkan hasil update dengan full read independen pada byte dan profil yang sama. Pakai penyimpanan terpisah. Untuk H03 jalankan juga jalur update B→C terpisah agar jalur itu ikut diuji.
2. Cocokkan fakta terurut, hash input, bukti relatif, cakupan dan unresolved setelah melepaskan ID proyek, ID run, ID snapshot, parent, waktu, statistik biaya serta ringkasan AI. Untuk profil berbeda, periksa pembatasan diff secara terpisah.
3. Sebelum dan sesudah setiap pemindaian, periksa daftar file dan hash target serta percobaan tulis bila tersedia. Bandingkan hanya dalam interval scan, jangan menghitung mutasi fixture antarversi sebagai tulisan scanner.
4. Catat hasil per kasus beserta batasan. Pemeriksaan dokumen P0.2 tidak menggantikan tes scanner P1–P3, tes lintas lapisan P5 atau pertanyaan penerimaan manual P0.4.

[Pemeriksa P3.4](verification/P3.4/check_equivalence.py) menjalankan [kasus otomatis](../tests/test_equivalence.py) dan mencocokkan [matriks](verification/P3.4/matrix.md). Setiap pasangan menggunakan dua proses CLI terpisah dan hanya sisi update yang mempertahankan riwayat. Pemeriksa membandingkan urutan yang diterbitkan, termasuk ID simpul dan ID bukti, tanpa menghapus duplikasi atau mengurutkan ulang hasil yang salah. Pemeriksaan saat profil berubah tetap membandingkan update dengan read penuh pada profil tujuan yang sama. Perbandingan dua profil berbeda melalui diff diuji terpisah di P3.3.

## 7. Generator benchmark · P7.1

[Generator mandiri](../tests/benchmark_fixture.py) membuat modul Python atau TypeScript dalam direktori baru. [Matriks acuan](verification/P7.1/matrix.json) mencatat 30 konfigurasi dengan seed 71. Contoh ini membuat tepat 1.000 file di bawah root pengembangan.

```powershell
.venv\Scripts\python.exe -I -B -S tests/benchmark_fixture.py --target .p71-probe --size 1000 --shape shared --language python --seed 71
```

`--target` harus baru dan induknya sudah ada. Generator menolak direktori yang sudah ada, termasuk direktori kosong. Jika proses terputus, abaikan hasil parsial dan pilih folder baru. Untuk otomasi, gunakan subfolder baru di bawah `TemporaryDirectory(dir=ROOT)`. Pisahkan target, laporan dan indeks. Jangan jalankan atau impor program sintetis.

| Opsi | Pilihan |
|---|---|
| `--size` | 100, 1000, 10000. Wajib |
| `--shape` | baseline (default), sparse, dense, deep, shared |
| `--language` | python (default) atau typescript |
| `--seed` | Integer 0 sampai 4294967295. Default 71 |

### Bentuk graph acuan

| Bentuk | Impor per pemakai | Jalur terpanjang dalam edge | Pemakai langsung m00000 untuk 100 / 1.000 / 10.000 file |
|---|---:|---:|---:|
| baseline | 2 | 4 | 0 / 0 / 0 |
| sparse | 1 | 4 | 0 / 0 / 0 |
| dense | 6 | 4 | 0 / 0 / 0 |
| deep | 2 | 32 | 0 / 0 / 0 |
| shared | 2 | 4 | 72 / 720 / 7.200 |

Sepuluh persen modul pertama tidak mengimpor apa pun. Modul lain terbagi dalam lapisan. Setiap pemakai mempunyai satu target di lapisan sebelumnya. Target tambahan berada di lapisan yang lebih awal. Semua target dari satu pemakai berbeda dan ber-ID lebih kecil. Tidak ada siklus. Tiap file berisi satu fungsi. Tiap impor menghasilkan satu panggilan langsung.

Untuk N file dan K impor per pemakai, acuan berisi N relasi `declares`, 0,9 × N × K relasi `imports` dan jumlah `calls` yang sama. Bentuk `deep` mengatur panjang rantai impor. Profil pembacaan CLI ditentukan terpisah. Pada `shared`, 80% pemakai mengarahkan satu impor ke m00000 tanpa menambah kepadatan. File terakhir tidak punya pemanggil dan dapat dipakai untuk uji perubahan lokal.

### Reproduksi dan penggunaan

Panggil `generate(target, Spec(size, shape, seed, language))` dari modul generator untuk mendapat metadata sebagai dictionary. CLI menulis metadata yang sama ke stdout dalam bentuk JSON. Simpan di luar target. `leaf` menunjuk file terakhir. `hub` menunjuk m00000 pada bentuk shared dan bernilai null pada bentuk lain. `max_users` menghitung jumlah pemakai langsung terbesar. `bytes` menghitung isi file sebelum overhead filesystem.

- `files_sha256` dihitung atas gabungan nama relatif berurutan, satu byte NUL dan digest SHA-256 biner isi masing-masing file. Isi ditulis sebagai byte ASCII dengan newline LF.
- `graph_sha256` menghitung SHA-256 dari baris `id:target1,target2` dalam urutan ID numerik, target terurut, tanpa padding, setiap baris berakhir LF. Ini mengidentifikasi topologi input. Hash graph snapshot CLI juga mencakup fakta dan bukti lain.
- Untuk ukuran, bentuk dan seed yang sama, kedua bahasa berbagi topologi. Hash isi berbeda menurut bahasa. [Tes regresi](../tests/test_benchmark_fixture.py) memeriksa resep terhadap matriks. [Replay penuh](verification/P7.1/check_fixtures.py) membandingkan dua folder fisik per konfigurasi. [Hasil P7.1](verification/P7.1/RESULTS.md) merinci cakupan pemeriksaan CLI.

Fixture datar ini mengisolasi jumlah berkas dan bentuk dependensi. Gunakan fixture tiket untuk alur lintas bahasa, izin, HTTP, efek samping dan perubahan kontrak.

## 8. Pengukuran satu putaran · P7.2

[Runner benchmark](../tests/benchmark_runner.py) selalu membuat direktori sementara baru di workspace pengembangan. Opsi `--size` menerima 100, 1000 atau 10000. Setiap ukuran memakai satu riwayat terisolasi. Semua operasi berjalan berurutan agar ukuran dan kondisi cache jelas. Gunakan lingkungan parser yang sama dan jalankan dari root pengembangan.

```powershell
.venv\Scripts\python.exe -I -B tests/benchmark_runner.py --size 100
```

Runner menulis progres ke stderr dan satu laporan JSON ke stdout jika seluruh pemeriksaan berhasil. Data masukan berasal dari [matriks P7.1](verification/P7.1/matrix.json) untuk TypeScript shared, seed 71. SHA-256 isi diperiksa sebelum pembacaan pertama. Jangan arahkan runner ke proyek pengguna. Runner tidak menerima path target eksternal.

| Urutan | Kasus | Operasi dan perubahan dari induk |
|---|---|---|
| S001 | cold | read structural pada indeks kosong |
| S002 | reread | read structural penuh pada input yang sama |
| S003 | noop | update tanpa perubahan |
| S004 | leaf | Tambahkan `1 +` pada ekspresi return file terakhir yang tidak diimpor modul lain |
| S005 | percent | Terapkan perubahan yang sama pada 1% file tepat sebelum file terakhir. Tidak menyentuh ulang file S004 |
| S006 | hub | Ubah return di m00000.ts, modul bersama untuk 80% file pengimpor |
| S007 | global | Tambahkan tsconfig.json dengan `compilerOptions.baseUrl` bernilai titik. Perubahan konfigurasi resolver memicu GLOBAL_CHANGE |
| Setelah S007 | diff | Bandingkan S001 dengan S006 langsung, melintasi lima transisi dalam profil yang sama |
| Setelah diff | show | Buka graph S001 saat pointer aktif tetap S007 |

Kondisi S004 sampai S007 bersifat kumulatif dengan kumpulan file yang berbeda. Tambahan konfigurasi pada S007 menjadikan jumlah file inventaris N + 1, sedangkan jumlah modul TypeScript tetap N. Perubahan return menguji pembaruan bukti tanpa mengganti bentuk panggilan. Diff memakai S006 agar perubahan konfigurasi S007 tidak membatasi perbandingan. Show hanya membuka versi lama, tidak melakukan checkout atau pemulihan transaksi SQLite.

Untuk tiap tahap, runner mengukur proses CLI baru dengan output Markdown. Waktu mencakup startup, pembacaan atau kueri, serialisasi dan pengambilan stdout. Persiapan, mutasi fixture, audit input setelah proses dan pembacaan metadata SQLite berlangsung di luar pengukuran. Setelah seluruh pengukuran, runner memutar balik perubahan pada salinan sintetis untuk membandingkan hasil setiap update yang mengubah input dengan read penuh pada indeks kosong yang terpisah.

[Hasil P7.2](verification/P7.2/RESULTS.md) menyertakan [kondisi mesin dan cache](verification/P7.2/environment.json), [pemeriksa laporan](verification/P7.2/check_results.py) dan [diagnosis per tahap](verification/P7.2/diagnose.py). Gunakan pemisahan yang sama untuk pengulangan P7.3.

## 9. Pengukuran berulang · P7.3

[Pengukur](../tests/benchmark_repeat.py) memakai urutan dan pemeriksaan bagian 8. Per ukuran, gunakan lima direktori sementara dan indeks baru, satu per putaran. Setiap putaran memuat sembilan operasi yang diukur serta empat pembacaan penuh independen sesudahnya. Semua perubahan pada fixture yang baru dibuat. Perintah pengukuran tidak menerima direktori target. Gunakan Windows dan lingkungan parser proyek untuk mengumpulkan sampel. Pemeriksa laporan bisa dijalankan tanpa API Windows.

```powershell
.venv\Scripts\python.exe -I -B tests/benchmark_repeat.py 100 --iteration 1
.venv\Scripts\python.exe -I -B tests/benchmark_repeat.py growth
.venv\Scripts\python.exe -I -B docs/verification/P7.2/diagnose.py 10000
.venv\Scripts\python.exe -I -B docs/verification/P7.3/check_results.py
```

- Ganti 100 dengan 1000 atau 10000 dan nomor putaran dengan 1–5. Jalankan berurutan. Progres dikirim ke stderr dan JSON ke stdout. Jaga hasil asli saat mengulang. Gunakan salinan workspace bila hendak mengganti seluruh data acuan.
- `wall_ms` meliputi pembuatan proses baru, pembungkus pengukuran, eksekusi CLI, pengambilan penghitung dan penangkapan Markdown. [Pembungkus Windows](../tests/benchmark_process.py) menjalankan berkas CLI asli di interpreter yang sama agar penghitung mencakup proses Python yang membaca kode. Biaya generator, audit eksternal, SQLite setelah proses dan kontrol independen tidak masuk.
- `peak_bytes` adalah PeakWorkingSetSize dari proses CLI. `read_bytes` adalah ReadTransferCount hingga CLI selesai, mencakup impor, input dan basis data, termasuk pembacaan yang mungkin dilayani cache sistem. Angka ini tidak mengukur lalu lintas fisik SSD. `context_bytes` menghitung byte stdout Markdown yang dapat dikonsumsi agent. Jalur struktural ini offline, tanpa panggilan AI atau token model.
- `parsed` berasal dari metrik run tersimpan untuk penulisan snapshot. Kueri diff dan show membaca riwayat, sehingga parsing sumber bernilai nol dan ukuran indeks memakai S007. `fact_differences` hanya dicatat untuk snapshot. Nilai nol mensyaratkan hash graph, manifest dan konfigurasi yang sama dengan acuan. Selisih menggagalkan putaran sebelum laporan diterbitkan.
- `growth` membuat baseline baru berisi 100 modul, lalu menjalankan 100 update identik di indeks yang sama. `metadata_bytes` adalah total panjang BLOB `snapshots.metadata` dan `runs.body`. `index_bytes` adalah ukuran file SQLite utama setelah koneksi ditutup. Kedua angka menjawab pertanyaan berbeda karena SQLite juga memakai halaman, indeks internal dan ruang kosong.
- Diagnosis 10.000 file dijalankan terpisah. `inventory` pada laporan ini mengecualikan `file_read` dan `path_check`. Jumlahkan ketiganya untuk membandingkan porsi inventarisasi dengan P7.2. `syntax` tetap terpisah.

[Hasil P7.3](verification/P7.3/RESULTS.md) memberikan ringkasan dan rentang. [Agregat](verification/P7.3/summary.json) menyimpan minimum, median dan maksimum per metrik. Untuk menghitung ulang dari bukti, gunakan pemeriksa tanpa argumen. Opsi `--save` hanya membuat agregat bila file tujuan belum ada.

## 10. Privasi dan keandalan · P7.4

[Fixture privasi](../tests/privacy_fixture.py) membuat tiga direktori sementara terpisah dalam workspace pengembangan. Jalankan tanpa argumen. Seluruh sumber, nilai rahasia, instruksi dan tautan dibuat untuk pengujian. Folder `outside` juga berada di direktori sementara. Jalankan tes dengan parser TypeScript yang sama seperti P2.1.

```powershell
.venv\Scripts\python.exe -I -B -m unittest discover -s tests -p test_privacy.py -v
.venv\Scripts\python.exe -I -B tests/privacy_fixture.py
```

1. Pada riwayat pertama, cocokkan file yang lolos inventaris dan daftar hubungan yang ditulis manual. Bandingkan graph sebelum dan sesudah update kosong. Ubah hanya literal pada satu file, lalu cocokkan hasil update dengan pembacaan penuh pada penyimpanan terpisah.
2. Pada riwayat kedua, arahkan link ke luar target sintetis dan arahkan jalur output kembali ke target. Tolak tujuan yang dinormalisasi ke dalam target serta folder ekspor yang dialihkan. Periksa isi dan waktu modifikasi sumber serta folder luar. Pada Windows, catat status symlink file terpisah dari junction direktori.
3. Pada riwayat ketiga, buat manifest JSON rusak dan sintaks Python tidak valid secara bergantian. Periksa pointer S001, objek, cache serta ketiadaan ekspor S002 sebelum pemulihan. Setelah perbaikan, S002 harus dapat memakai ulang hasil sebelumnya.

[Pengawas proses CLI](../tests/privacy_guard.py) memasang audit hook di proses Python baru untuk tiap perintah. Pengawas menolak operasi socket, eksekusi proyek, pembukaan file umpan yang dikecualikan serta penulisan ke target yang dapat diamati hook. Audit keluaran melewati tautan. Simpan hanya ringkasan tanpa nilai penanda, isi fixture atau lokasi absolut. Lihat [hasil dan batas pengujian](verification/P7.4/RESULTS.md) untuk prosedur viewer offline dan pengecekan cache.
