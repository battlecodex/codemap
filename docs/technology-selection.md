# Pemilihan teknologi · P0.3

[Master plan](../MASTER-PLAN.md) · [Kontrak v1](contracts.md) · [Fixture](fixtures.md) · [Bukti uji](verification/P0.3/RESULTS.md) · [Roadmap](../ROADMAP.md)

**Keputusan awal untuk P1–P3.** Gunakan CLI Python dengan pustaka standar untuk inventaris dan penyimpanan, `ast` untuk Python, serta Tree-sitter untuk TS/TSX. Gunakan satu database SQLite lokal per proyek untuk riwayat, dengan JSON sebagai format pertukaran. Distribusikan satu direktori skill yang dapat diekstrak, ditambah paket wheel terpisah sesuai platform untuk analisis TS/TSX.

Tujuan utama adalah pembacaan tanpa menjalankan aplikasi target, riwayat yang tetap dapat dibuka setelah update gagal, dan instalasi yang bisa disiapkan tanpa Git maupun jaringan saat digunakan. Pilihan ini berlaku untuk prototipe. Versi yang diuji membentuk baseline eksperimen, bukan janji kompatibilitas seluruh platform.

## 1. Aturan keputusan

1. Gugurkan rancangan yang mewajibkan penulisan ke proyek target, menjalankan kodenya, mengandalkan Git untuk identitas, atau menghubungi layanan eksternal saat scan.
2. Untuk fungsi yang sama, dahulukan bukti akurat, kegagalan yang terlihat, pemulihan versi dan kemudahan instalasi offline. Pertimbangkan jumlah runtime, dukungan Windows dan kewajiban distribusi.
3. Bedakan bukti uji lokal, kemampuan yang tercantum dalam dokumentasi, dan hipotesis yang masih memerlukan benchmark. Tidak ada peringkat performa dari sampel kecil. Jev tidak tersedia. Penilaian berikut dibuat oleh Codex.

## 2. Parser dan runtime

| Kandidat | Hasil dan batas semantik | Distribusi offline dan lisensi | Keputusan |
|---|---|---|---|
| CPython 3.12 + `ast` | Deklarasi, import, pemanggilan dan SyntaxError Python pada uji lokal. Tata bahasa mengikuti interpreter. Tidak memproses TSX | Sudah dalam pustaka standar. [Python 3.12 dan pemberitahuan komponennya](https://docs.python.org/3.12/license.html) | Core dan parser Python utama |
| Binding Tree-sitter Python + grammar Python | Satu pola traversal lintas bahasa. Mendeteksi syntax error sampel. Menambah dependency native untuk kemampuan yang sudah tersedia | Tambahan wheel grammar Python, MIT. [Metadata versi 0.25.0](https://pypi.org/project/tree-sitter-python/0.25.0/) | Pembanding saja. Evaluasi lagi bila perlu analisis Python parsial |
| Binding Tree-sitter Python + grammar TypeScript dan TSX | Ekstraksi struktur TS/TSX lokal berhasil. Grammar permisif pada kasus generik. Tidak menyediakan resolusi tipe lintas proyek | Dua wheel native untuk runtime Python. MIT untuk [binding](https://github.com/tree-sitter/py-tree-sitter) dan [grammar](https://github.com/tree-sitter/tree-sitter-typescript) | Parser utama .ts dan .tsx di P2 |
| Node + TypeScript Compiler API | Membaca TS/TSX dan membedakan contoh ambigu. Eksperimen hanya memakai sintaks dan transpile. Resolusi simbol lintas file belum diuji. Python perlu parser lain | TypeScript [Apache-2.0](https://github.com/microsoft/TypeScript/blob/main/LICENSE.txt), [Node dan komponen bawaannya](https://github.com/nodejs/node/blob/main/LICENSE). Paket npm dapat dipersiapkan lebih dulu | Pembanding untuk pengujian, calon resolver opsional bila banyak alias tidak terselesaikan |

Rujukan API yang diperiksa mencakup [Python AST](https://docs.python.org/3.12/library/ast.html), [binding Tree-sitter 0.27.0](https://pypi.org/project/tree-sitter/0.27.0/), [grammar TS/TSX 0.23.2](https://pypi.org/project/tree-sitter-typescript/0.23.2/), [Compiler API](https://github.com/microsoft/TypeScript/wiki/Using-the-Compiler-API) dan [JSX](https://www.typescriptlang.org/docs/handbook/jsx.html).

### Dampak pada kontrak

- P1 menjalankan inventaris tanpa parser tambahan. P2 memetakan `.py` ke ast, `.ts` ke language_typescript dan `.tsx` ke language_tsx. Pemetaan berdasarkan ekstensi dipertahankan walaupun grammar lain mampu menghasilkan tree.
- Pada uji lokal, Tree-sitter menerima `<T>(value: T): T => value` di dalam berkas TSX, sedangkan TypeScript memberikan diagnostik 17008, 1382 dan 1005. Jadikan contoh ini regresi. `parsed` hanya menyatakan parser profil berhasil memproses file. Jangan menyebutnya lulus kompilasi, type check, atau runtime.
- Baca byte melalui scanner, batasi ukuran sebelum parsing. Pertahankan hash byte mentah. Normalisasi posisi ke baris 1-based inklusif, termasuk kasus akhir node pada awal baris berikutnya. Jangan memperlakukan offset byte UTF-8 sebagai indeks karakter. Uji CRLF, Unicode dan encoding tak didukung di P2.
- Jika input wajib memiliki SyntaxError, node ERROR/missing atau binding wajib tidak tersedia, laporkan kegagalan profil dan tahan publikasi. Bila masih ada inventaris berguna, gunakan partial. Jika tidak ada hasil tepercaya, gunakan error. Profil inventaris eksplisit tetap boleh membuat baseline sesuai cakupannya. Jangan diam-diam menurunkan profil update menjadi inventaris.
- Masukkan versi interpreter, grammar, parser, resolver, konfigurasi efektif dan dukungan bahasa ke fingerprint profil. Ketika berubah, ikuti aturan full read dan limited diff di kontrak. Tidak perlu menyimpan AST mentah penuh per versi.
- Simpan unresolved untuk import dinamis atau alias ambigu. Uji dahulu apakah resolver tambahan memperbaiki hasil pada jawaban acuan P0.4. Jika menggunakan Compiler API nanti, batasi akses file melalui host pembaca terkontrol dan jangan memuat plugin atau konfigurasi executable milik target.

## 3. Penyimpanan riwayat

| Kandidat | Konsistensi dan penggunaan ruang | Operasi dan lisensi | Keputusan |
|---|---|---|---|
| Satu dokumen JSON mandiri per snapshot | Mudah dibaca, tetapi uji dua dokumen identik menggandakan payload graph. Pergantian pointer dan koordinasi penulis perlu mekanisme lain | [JSON pustaka standar](https://docs.python.org/3.12/library/json.html), lisensi Python, lokal | Ekspor portabel, fixture dan laporan |
| SQLite dengan objek beralamat hash dalam database yang sama | Objek, metadata versi dan pointer bisa masuk satu transaksi. Dua versi uji memakai satu payload. Penulis kedua menerima BUSY | [sqlite3](https://docs.python.org/3.12/library/sqlite3.html) melalui Python. Mesin [SQLite public domain](https://www.sqlite.org/copyright.html). Periksa modul saat instalasi | Pilihan awal P1–P3 |
| SQLite untuk indeks, objek immutable di filesystem | Dapat memisahkan objek besar, tetapi transaksi SQLite tidak mencakup file eksternal. Perlu staging, validasi, pemulihan orphan dan GC | Pustaka standar yang sama. Analisis desain, belum diuji | Pertimbangkan jika P7 menunjukkan biaya objek di DB terlalu besar |

**Protokol yang disarankan.** Database berada di luar target pada disk lokal. Gunakan satu database per project, ID snapshot unik lintas lane, pointer aktif per lane. Saat menghitung graph, jangan menahan transaksi tulis panjang. Ambil base, siapkan hasil, mulai transaksi tulis singkat, pastikan base masih sama, lalu tambahkan objek yang belum ada, metadata snapshot dan pointer. Jika base berubah, batalkan publikasi. Simpan catatan upaya gagal terpisah dari transaksi yang dibatalkan. Jangan mengabaikan error selain benturan hash yang telah diverifikasi.

Manifest dan graph lengkap tetap bisa diekspor sesuai kontrak. Simpan referensi dari snapshot ke objek immutable. Pada perubahan sebagian, sasaran P3 adalah memakai ulang fragmen per file atau modul dan menjaga hash kanonik graph utuh. Uji P0.3 hanya membuktikan reuse objek identik. Menyimpan satu graph penuh untuk setiap perubahan kecil masih berisiko memboroskan ruang. Ukur pertumbuhan untuk no-op dan mutasi lokal terpisah di P7.

Hindari indeks aktif bersama pada network share. Lihat [batas penggunaan SQLite](https://www.sqlite.org/whentouse.html) dan [atomic commit](https://www.sqlite.org/atomiccommit.html). P3 tetap perlu menguji crash proses, disk penuh, penulis beda proses, integritas hash dan pemulihan. Jangan menonaktifkan journaling untuk mengejar angka benchmark.

## 4. Distribusi dan penggunaan enam host

| Kandidat | Prasyarat, offline dan portabilitas | Risiko serta lisensi | Keputusan |
|---|---|---|---|
| Direktori skill dalam arsip ZIP yang diekstrak + helper Python + paket wheel per platform | Tanpa Git. P1 butuh Python dengan sqlite3. Profil TS/TSX butuh wheel yang cocok. Instalasi lokal wheel berhasil di Windows x64 | Kelola kecocokan ABI, versi dan pemberitahuan MIT. Gunakan Python milik pengguna | Distribusi awal |
| Satu file Python zipapp tanpa ekstraksi | Ringkas untuk kode Python murni. Ekstensi native perlu disediakan di luar arsip | [Batas zipapp untuk ekstensi C](https://docs.python.org/3.12/library/zipapp.html). Tetap perlu Python dan lisensi komponen | Tidak menyelesaikan distribusi parser native |
| Paket npm + host Node | Instalasi pembanding TypeScript dari cache berhasil. Python tetap memerlukan dukungan tersendiri jika memakai ast | Perlu Node dan pengelolaan paket tambahan. Tinjau Apache-2.0, lisensi runtime dan dependency yang benar-benar disertakan | Opsional untuk pengujian compiler |
| Instruksi Markdown saja | Dapat dibaca tanpa helper jika host mendukung skill | Tidak menjamin hashing deterministik, transaksi dan diff. Lisensi proyek ditetapkan di [P9.3](verification/P9.3/RESULTS.md) | Panduan orientasi saja, jangan laporkan snapshot sukses |

### Bentuk paket yang ditargetkan

- Satu direktori `read-codebase/` memuat `SKILL.md`, `references/` dan `scripts/` sesuai [spesifikasi Agent Skills](https://agentskills.io/specification). Resolve path helper dari direktori instalasi skill. Teruskan root dan lokasi data sebagai argumen terpisah tanpa merangkai shell string.
- Siapkan paket wheel untuk OS, arsitektur dan ABI Python yang diuji. Gunakan daftar versi dan hash yang diverifikasi, lingkungan terisolasi di luar target, instalasi [pip tanpa indeks](https://pip.pypa.io/en/stable/cli/pip_install/) dan pemeriksaan impor sebelum aktivasi. Tidak mengunduh dependency saat scan. Jika wheel tidak tersedia, jelaskan profil yang tersedia.
- Pilihan distribusi tidak mencakup bundel interpreter, kode alat pembanding, atau library viewer. Setiap ZIP menyertakan [lisensi MIT proyek](../LICENSE) dan [pemberitahuan komponen eksternal](../THIRD_PARTY_NOTICES.txt). Periksa ulang isi setiap arsip sebelum distribusi.
- Gunakan adapter tipis untuk Claude Code, Codex, Antigravity, Kiro, OpenCode dan Hermes Agent. Lihat [matriks dan dokumentasi host](../MASTER-PLAN.md#8-distribusi-dan-referensi). Setiap adapter mengarah ke operasi yang sama. Jika host tidak dapat menjalankan helper atau alias sudah digunakan, laporkan keterbatasan tanpa menimpa command. Dukungan per host tetap belum diuji sampai P8.

## 5. Kondisi untuk meninjau ulang

| Fase | Pemeriksaan yang perlu dilakukan | Bila gagal |
|---|---|---|
| P1 | Jalankan inventaris dan baseline tanpa Node, tanpa Git dan tanpa wheel parser. Tolak output yang kembali ke target | Benahi batas core sebelum menambah parser |
| P2 | Uji grammar, nomor baris, alias, re-export, sintaks ambigu, file rusak dan import siklik terhadap acuan | Bandingkan resolver TS pada fixture sama. Jangan menutupi gap dengan tebakan |
| P3 | Update sama dengan full read, crash tidak menggeser pointer, konflik penulis terlihat | Tinjau transaksi dan invalidasi sebelum optimasi |
| P7 | Ukur RAM, durasi dan pertumbuhan indeks untuk 100 no-op dan perubahan kecil di 10.000 file | Bandingkan segmentasi objek dan penyimpanan eksternal dengan beban sama |
| P8 | Instalasi bersih offline di OS sasaran, enam host, alias dan perpindahan sesi | Batasi matriks dukungan pada kombinasi yang lulus dan dokumentasikan fallback |

Keputusan ini cukup untuk menyiapkan pertanyaan penerimaan P0.4. Belum ada pemilihan viewer, implementasi scanner atau perubahan skema v1.
