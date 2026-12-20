# Kontrak read-codebase v1 · P0.2

[Master plan](../MASTER-PLAN.md) · [Fixture dan hasil acuan](fixtures.md) · [Roadmap](../ROADMAP.md) · [Versi, migrasi dan rollback](versioning.md)

Kontrak ini menetapkan perilaku yang harus diuji oleh implementasi berikutnya. Contoh JSON adalah data sintetis. P0.3 menetapkan [teknologi prototipe](technology-selection.md). [Helper CLI](../skills/read-codebase/scripts/read_codebase.py) mendukung validasi, inventaris lokal, read, update, quick, status, history, show, diff, graph, architecture, frontend, backend, database, events, layers, flow, deep, impact, ask, verify, index dan laporan. [Adapter P8.1](host-adapters.md) sudah diuji dari paket lokal. [Pemasangan P8.2](verification/P8.2/RESULTS.md) teruji di profil simulasi. [Integrasi P8.3](verification/P8.3/RESULTS.md) teruji sebagian dengan respons sintetis dan tool lokal.

## 1. Permintaan

Adapter host mengubah input menjadi operasi dan daftar argumen. Gunakan bentuk lengkap di bawah untuk dokumentasi lintas host. Pada Codex gunakan `$read-codebase` sebagai pengganti `/read-codebase`. Root proyek berasal dari konteks kerja yang dipilih pengguna, lokasi output dari konfigurasi terpisah. Jika ada beberapa root dan pilihan belum jelas, kembalikan `AMBIGUOUS_ROOT` sebelum membuka indeks.

Pada P8.1 `scripts/host_request.py` menerima pemicu lengkap host atau argumen setelah pemilihan skill secara eksplisit lewat stdin UTF-8. Stream kosong ditolak. Alias pendek dalam tata bahasa inti belum didaftarkan dan ditolak oleh adapter paket.

```text
request  = "/read" | "/update" | prefix [ action ]
prefix   = "/read-codebase" | "$read-codebase"
action   = "read" | "update" | "quick" | "deep" | "history" | "status"
         | "show" id | "diff" id id | view [ "--at" id ]
view     = "graph" [ graph-op ] | "architecture" | "frontend" | "backend" | "database" | "events" | "layers"
         | "verify" | "index" | ( "flow" | "impact" ) text | "ask" text [ "--budget" bytes ]
graph-op = [ ( "search" | "callers" | "neighbors" ) text ] "--limit" count
         | ( "search" | "callers" | "neighbors" ) text
         | "path" text text [ "--depth" depth ] | "export"
count    = bilangan desimal 1 sampai 100 tanpa padding
depth    = bilangan desimal 1 sampai 12 tanpa padding
bytes    = bilangan desimal 512 sampai 65536 tanpa padding
id       = S diikuti minimal tiga digit desimal, nilai positif
text     = satu string JSON berkutip ganda, tidak kosong setelah trim
```

- Pisahkan token dengan spasi di luar kutipan. Kata kunci peka huruf. ID kanonik memakai padding minimum tiga digit, misalnya `S001` dan `S1000`. Tolak `S000`, `S0001`, teks kosong, opsi ganda, operand kurang atau berlebih dan aksi tak dikenal dengan `INVALID_ARGUMENT`. Jangan mengeksekusi isi teks sebagai shell.
- Prefix tanpa aksi berarti `read`. Alias pendek hanya untuk operasi tanpa argumen. Jika nama alias sudah dipakai, adapter tidak mendaftarkannya dan menyarankan bentuk lengkap. Jangan mengambil alih perintah asli. Jika host tidak mendukung slash, teruskan operasi yang sama lewat pemilih skill.
- `show` dan `diff` memakai ID eksplisit. Tampilan lain memakai `--at` atau snapshot aktif. `history` dan `status` boleh kosong. Kueri yang membutuhkan versi tanpa baseline menghasilkan `NO_BASELINE`, ID eksplisit yang tidak ada menghasilkan `SNAPSHOT_NOT_FOUND`. Jangan mengganti ID yang hilang dengan versi aktif.
- `/read-codebase flow "Daftar tiket" --at S002` valid. `/read-codebase diff S001` dan `/update --at S001` tidak valid. `diff S002 S001` membandingkan mundur. `diff S001 S001` menghasilkan perubahan kosong bila versi valid.

### Pemeriksaan awal CLI · P1.1

Dari root pengembangan, contoh berikut memeriksa direktori dokumentasi sebagai target dan direktori keluaran hipotetis di luarnya. Tidak ada direktori atau file yang dibuat.

```powershell
python -I -B skills/read-codebase/scripts/read_codebase.py --check --root docs --output .example-data --request '/read-codebase flow "Daftar tiket" --at S002'
```

Gunakan path absolut ketika memanggil dari adapter. Path relatif pada CLI dihitung dari direktori kerja proses. Untuk input dinamis gunakan `--request -` dan UTF-8 melalui stdin. Batas permintaan 65.536 byte. Jangan menyisipkan teks pengguna ke perintah shell.

Keberhasilan validasi memakai `operation=preflight`, `status=ok` dan data berisi `action`, `snapshots` sesuai urutan permintaan, `output_source` serta `executed=false`. Ini hanya memvalidasi bentuk ID dan lokasi. Tidak ada verifikasi keberadaan versi, pemeriksaan izin tulis, pembukaan indeks atau pembuatan run.

| Input atau keadaan | Kebijakan |
|---|---|
| Root | Tepat satu `--root` yang sudah ada. Jika kosong dari daftar argumen, ganda atau bukan direktori, gunakan ROOT_REQUIRED, AMBIGUOUS_ROOT atau INVALID_ROOT |
| Output | Urutan prioritas `--output` (argument), `READ_CODEBASE_HOME` (environment), direktori data pengguna (default). Nilai eksplisit yang salah tidak dialihkan otomatis |
| Default | Windows memakai LocalAppData, macOS memakai Library/Application Support, platform lain memakai XDG_DATA_HOME atau ~/.local/share. Tambahkan subfolder read-codebase |
| Kesalahan lokasi | UNSAFE_OUTPUT untuk target atau turunannya termasuk melalui junction. INVALID_OUTPUT untuk path tidak valid atau tidak bisa diverifikasi. Validasi ulang tepat sebelum menulis pada fase penyimpanan |
| Kesalahan sintaks | INVALID_ARGUMENT. Respons gagal sebelum run memakai data null, exit code 1 dan diagnosis tanpa menggemakan teks pertanyaan |

### Inventaris lokal · P1.2

Gunakan mode terpisah dari root pengembangan untuk mencoba pemindaian paket skill sendiri.

```powershell
python -I -B skills/read-codebase/scripts/read_codebase.py --inventory --root skills/read-codebase
```

Mode ini hanya menerima satu root eksplisit. Jangan gabungkan dengan --check, --request atau --output. Hasil berupa satu objek JSON di stdout dengan operation inventory. Tidak ada direktori data, run persisten atau snapshot. --check tetap hanya memvalidasi.

| Field data | Makna pada profil inventaris |
|---|---|
| files | Path relatif dengan pemisah slash, bahasa berdasarkan nama atau ekstensi dan ukuran byte. Urutan berdasarkan path. Tidak berisi kode, hash atau nomor baris |
| languages | Jumlah file inventaris per kategori bahasa |
| stack | Nama framework atau alat yang dikenal dan path manifest yang mendeklarasikannya. Sumber terbatas pada package.json, requirements.txt dan pyproject.toml. Tidak membuktikan pemakaian runtime |
| coverage | found = eligible + jumlah skipped. eligible = parsed + failed. Di sini parsed berarti teks berhasil diinventarisasi, tanpa analisis AST |
| pruned | Direktori yang tidak ditelusuri, tautan, reparse point dan entri khusus. Isi yang tidak dikunjungi tidak dihitung sebagai file |
| issues, complete | Jumlah masalah per kategori dan kelengkapan untuk profil ini. Status ok (0) bisa memiliki pengecualian terencana. Partial (2) menunjukkan celah. Error (1) tanpa data jika root atau aturan utamanya gagal atau semua pembacaan eligible gagal |

**Kebijakan versi awal.** Batas file teks 1 MiB, UTF-8 dengan atau tanpa BOM. File berisi byte nol, encoding lain atau tipe tak dikenal dicatat sebagai skipped. Metadata diperiksa sebelum membaca. Jangan membuka file sensitif yang cocok dengan aturan nama, database lokal, hardlink, file terlalu besar dan file yang diabaikan. Singkirkan direktori keluaran build, vendor, upload, backup, data privat dan cache sebelum masuk. Kategori lengkap terlihat di [scanner](../skills/read-codebase/scripts/inventory.py). Filter nama tidak mendeteksi semua rahasia yang tertanam dalam kode biasa. Perlakukan laporan berisi path sebagai data lokal privat.

**Aturan ignore.** [Matcher lokal](../skills/read-codebase/scripts/ignore_rules.py) membaca .gitignore lalu .read-codebaseignore per direktori, termasuk tanpa Git. Aturan anak diterapkan setelah aturan induk. Pola terakhir yang cocok menentukan hasil. Mendukung pola nama, awalan / relatif ke direktori aturan, akhiran / untuk direktori, *, ?, kelas karakter, ** antarkomponen, komentar dan negasi !. Direktori yang sudah dipangkas tidak dibuka kembali. Negasi tidak dapat menonaktifkan pengecualian bawaan. Jika aturan tidak dapat dipercaya, hentikan cabang tersebut. Batas 64 KiB per file aturan dan 4.096 pola aktif. File aturan yang terbaca dihitung dalam skipped.ignore_config.

Ini subset [semantik gitignore](https://git-scm.com/docs/gitignore) dengan pencocokan tanpa membedakan kapitalisasi di Windows. Tidak memakai indeks Git, ignore global, .git/info/exclude atau konfigurasi core.ignoreCase. Jangan mengasumsikan kesetaraan penuh untuk escape kompleks atau kelas karakter POSIX. Untuk nama saudara, benturan setelah NFC dan casefold dilaporkan sebagai collision meski filesystem membedakan kapitalisasi. Ejaan asli dipertahankan untuk nama yang diterima.

**Batas integritas.** Root eksplisit diselesaikan ke direktori nyata. Lewati tautan di bawah root dan periksa kembali identitas sebelum membaca. Periksa identitas descriptor serta perubahan ukuran dan mtime saat baca. Ini mengurangi risiko pergantian entri tetapi tidak memberikan snapshot atomik atau isolasi penuh terhadap perubahan filesystem yang bersamaan. P1.3 perlu mengikat hash ke byte yang benar-benar dibaca, termasuk profil dan aturan efektif, tanpa menerbitkan inventaris yang gagal.

### Snapshot inventaris penuh · P1.3

Pilih mode `--baseline` untuk menyimpan hasil. Perintah berikut memperlihatkan format argumen. Ganti kedua path dengan direktori yang dipilih. Data tetap ada setelah CLI berhenti.

```powershell
python -I -B skills/read-codebase/scripts/read_codebase.py --baseline --root "<target>" --output "<data-eksternal>"
```

Gunakan lokasi eksternal yang sama untuk membuka riwayat yang sama. Prioritas lokasi mengikuti pemeriksaan awal CLI. Mode ini eksklusif terhadap --inventory, --check dan --request. Mode --inventory dan --check tetap tidak menyimpan data. Operasi versi tersedia melalui --request sejak P3.3.

| Bagian | Implementasi saat ini |
|---|---|
| Identitas | Project berupa P- dan SHA-256 dari path root nyata dengan normalisasi kapitalisasi OS. Root berbeda mendapat ID berbeda sekalipun nama dan isi sama. Pemindahan root mengubah ID. Direktori pengganti di path sama memakai identitas lama |
| Lokasi | Satu database SQLite di `<data-eksternal>/<project>/index.sqlite`. Simpan indeks pada disk lokal tepercaya. Tolak tautan di direktori proyek penyimpanan, file database dan file pendamping SQLite yang tidak aman |
| Respons sukses | operation baseline, data.run, data.manifest, data.coverage, summary inventory_only, languages, stack dan pruned. Informasi Git ada di manifest.git. ID run acak dan waktu UTC disimpan di luar daftar file |
| Isi | Setiap file eligible menyimpan path relatif, bahasa, ukuran byte, hash SHA-256 byte mentah sebelum decoding, state parsed dan reason null. Parsed di sini hanya inventaris. Graph kosong memakai empat daftar kosong nodes, edges, evidence dan unresolved sampai fase P2 |
| Profil | config_hash mencakup versi profil dan interpreter, batas ukuran, mode case-sensitive atau tidak serta hash pola ignore efektif per lokasi. Teks pola dan isi file tidak disimpan. Perubahan komentar aturan saja tidak mengubah fingerprint |
| Konsistensi | Dua pemindaian penuh independen harus sama dengan metadata Git stabil. Jika ada perbedaan, ulangi pasangan pemeriksaan sekali. Setelah itu INPUT_UNSTABLE. Ini bukan snapshot filesystem serentak. Metrik parsed menghitung file pada hasil inventaris, bukan total operasi baca dua lintasan |
| Penyimpanan | Tabel objects menyimpan payload kanonik files, profile dan graph berdasarkan digest. Tabel snapshots menyimpan metadata dan checksum. Manifest lengkap dipulihkan melalui load_manifest. Tabel active menyimpan pointer per lane dan runs menyimpan catatan upaya |
| Transaksi | Cek base saat memulai transaksi tulis. Bila berubah atau penulis lain aktif, laporkan BUSY. Periksa checksum induk dan versi baru. Publikasikan objek, versi, run dan pointer dalam satu transaksi. Gagal atau partial tidak menerbitkan versi. Pencatatan kegagalan terpisah dan dapat gagal saat media penyimpanan tidak tersedia |

[Pembaca Git](../skills/read-codebase/scripts/git_metadata.py) hanya membaca metadata lokal di bawah direktori .git pada root eksplisit. Mendukung HEAD simbolis, loose refs, packed-refs hingga 4 MiB dan detached HEAD. Tidak menjalankan Git, hook, filter atau perintah proyek. Nilai dirty selalu null karena belum ada perbandingan dengan indeks Git. Perubahan tanpa commit dan file untracked dalam cakupan tetap masuk ke hash inventaris.

Tanpa .git, lane local dan git null. Jika metadata tidak dapat diselesaikan, termasuk .git berbentuk file pada linked worktree, gunakan lane git-unresolved dengan metadata null di setiap field. Riwayat ini belum bisa membedakan branch yang tidak teridentifikasi pada root sama. Jangan menganggap perpindahan branch pada linked worktree sudah didukung. Untuk repositori biasa gunakan branch/<nama> atau detached/<oid>.

### Operasi dan laporan · P1.4

Contoh PowerShell ini memakai paket skill sebagai target dan direktori saudara sebagai tempat penyimpanan. Hanya baris read yang membuat data persisten. Untuk target lain, pilih direktori data di luar target itu.

```powershell
$cli = 'skills/read-codebase/scripts/read_codebase.py'
$target = 'skills/read-codebase'
$data = '.example-data'
python -I -B $cli --root $target --output $data --request '/read-codebase quick' --format markdown
python -I -B $cli --root $target --output $data --request '/read-codebase read' --save-reports
python -I -B $cli --root $target --output $data --request '/read-codebase status'
```

| Aksi lokal | Cakupan dan efek |
|---|---|
| read, prefix tanpa aksi atau /read | Inventaris penuh dan transaksi snapshot seperti baseline. Run memiliki requested=read. Summary bernilai baseline pada versi pertama, changed atau unchanged bila profil sebanding, profile_changed jika konfigurasi berbeda |
| quick | Pratinjau tanpa hash file, laporan tersimpan atau penulisan run dan pointer. Nilai run.active dan base menunjukkan pointer saat pratinjau dimulai. Snapshot null, actual preview dan complete false meski batas belum tercapai |
| status | Baca saja melalui SQLite mode=ro. Tidak memindai file sumber. Periksa identitas proyek, metadata Git untuk memilih lane, pointer, checksum manifest dan objek versi aktif. Indeks yang belum ada menghasilkan health empty tanpa membuat folder |

Pada read, changes membandingkan path dan hash dengan induk yang seprofil. Penggantian nama terlihat sebagai hapus dan tambah. Nilai null berarti tidak sebanding atau belum ada induk. Ini belum merupakan analisis perubahan arsitektur. Kegagalan scan tidak membuat versi. Pada status, last_run, last_status dan last_ms mengacu ke upaya persisten terakhir pada lane itu, termasuk upaya yang gagal. Coverage dan scope tetap milik snapshot aktif. Freshness unchecked berarti kondisi sumber belum diperiksa, unknown berarti upaya terakhir tidak lengkap atau gagal. Health ok hanya menilai indeks aktif.

Quick menelusuri secara melebar hingga dua tingkat subfolder dengan maksimal 32 direktori termasuk root dan 64 percobaan baca file sumber. Dalam satu direktori dahulukan nama manifest yang didukung. Nama entri dalam direktori yang dikunjungi tetap didaftar dan aturan ignore dibaca terpisah. Batas tersebut tidak menjamin durasi konstan pada direktori sangat besar. Limits memuat anggaran, truncated memuat batas yang benar-benar memangkas input. Pemangkasan terencana tetap bisa berstatus ok. Laporkan cakupan sebagai sampel.

**Format dan ekspor.** Stdout default adalah JSON v1. Gunakan --format markdown untuk ringkasan UTF-8. --save-reports berlaku pada read, deep dan update yang dieksekusi. Setelah snapshot terbit, buat subfolder baru `<data>/<project>/reports/<snapshot>/` berisi [INDEX.md](verification/P6.4/example/INDEX.md) dan [report.json](verification/P1.4/example/report.json). Jangan timpa folder versi yang sudah ada. Kegagalan ekspor memberi exit 2, status partial dan REPORT_NOT_SAVED. Run yang berhasil tetap ok dan snapshot tetap aktif. Periksa ekspor yang mungkin tidak lengkap. Jangan mengulang perintah otomatis karena akan membuat versi baru.

Status dan quick tidak memerlukan izin tulis. Laporan JSON read berisi path relatif dan hash. Simpan laporan sebagai data privat. P2.3 juga mendukung graph. Aksi lain yang belum tersedia ditolak saat eksekusi.

### Ekstraksi struktural · P2.1

Tambahkan `--profile structural` sebagai **argumen CLI** untuk read. Bentuk perintah skill tetap sama. Tanpa flag atau dengan `--profile inventory`, read mengikuti P1.4. Profil eksplisit ditolak pada quick, status, --check, --baseline dan --inventory. Perubahan profil membuat summary bernilai profile_changed. Status menampilkan profile bila ada versi aktif dan tetap dapat dibaca tanpa parser.

```powershell
.venv\Scripts\python.exe -I -B skills/read-codebase/scripts/read_codebase.py --root skills/read-codebase --output .example-data --request '/read-codebase' --profile structural --save-reports --format markdown
```

Lihat [persiapan lingkungan dan bukti P2.1](verification/P2.1/RESULTS.md). Parser memakai buffer yang di-hash pada lintasan verifikasi. Perubahan file atau aturan membatalkan lintasan seperti di P1.3. Hash tetap berasal dari byte asli. Parser menerima teks UTF-8 tanpa BOM dengan newline dinormalisasi. Modul kosong menggunakan anchor virtual baris 1.

| Nilai dalam data | Arti |
|---|---|
| coverage.parsed | Jumlah file inventaris, termasuk bahasa tanpa parser |
| analysis.parsed, unsupported, errors | Jumlah file yang berhasil diparse, hitungan per bahasa tanpa parser dan daftar kegagalan berisi path relatif, code serta line bila diketahui. File di luar cakupan scanner tetap di coverage.skipped |
| manifest.profile | depth structural, resolver none, versi extractor dan evidence, Python ast dan versi runtime, serta versi Tree-sitter bila dipakai. Profil masuk config_hash |
| graph.nodes, edges | Modul per path dan deklarasi bernama. Edge declares dari lingkup ke deklarasi. ID memakai path, induk, jenis, nama terkualifikasi dan urutan untuk deklarasi identik dalam lingkup sama |
| graph.imports, exports | Binding dengan source berupa ID lingkup, module berupa specifier atau null untuk ekspor lokal, name asal, alias, type_only, status dan evidence. Import efek samping memiliki name dan alias null. Ekspor default anonim dapat memiliki name null |
| graph.unresolved | Target import dan re-export menunggu resolusi. Ekspresi dinamis, nama yang tidak didukung atau specifier yang disamarkan dicatat tanpa edge tujuan |
| graph.evidence | Bukti relatif sesuai bagian 5. Perubahan posisi baris mengganti bukti dan graph_hash meski ID deklarasi tetap |

Python (.py dan .pyi) mendukung deklarasi kelas, fungsi, tipe, assignment serta import termasuk relatif. Daftar literal `__all__` memberi ekspor eksplisit. Manipulasi dinamis yang terdeteksi memberi dynamic_exports. Tanpa daftar, nama publik teramati hanya kandidat INFERRED. TS (.ts, .mts, .cts termasuk .d.ts) dan TSX (.tsx) memakai grammar terpisah. Dukung deklarasi umum, import tipe, default, namespace, alias dan re-export. Jangan menyimpulkan relasi calls dari import.

Graph sukses diikat lewat graph_hash ke objek SQLite, disertakan di JSON dan diringkas di Markdown. Tanpa bahasa yang didukung, analysis.parsed nol dan graph kosong. PARSE_ERROR, PARSER_LIMIT atau PARSER_UNAVAILABLE memberi status partial dan exit 2. Run gagal dapat tercatat, graph dan snapshot baru tidak diterbitkan, pointer lama bertahan. Pesan mentah parser dan teks sumber tidak diekspor. Nama simbol, path dan specifier tetap bisa sensitif.

### Resolusi lokal · P2.2

P2.2 melanjutkan profil `structural` dari P2.1 tanpa flag tambahan. [Contoh keluaran](verification/P2.2/example/INDEX.md) dan [graph lengkap](verification/P2.2/example/report.json) menggunakan dua read penuh. Versi sebelumnya tetap terikat pada profil dan objek graph masing-masing. Profil baru memakai extractor `syntax-2` dan resolver dengan version `local-1` serta configs berupa SHA-256 dari peta path ke hash semua tsconfig.json terinventarisasi. Perubahan konfigurasi, termasuk komentar, dapat memicu profile_changed. Profil inventory tetap sama.

**Lookup.** Batasi kandidat pada modul dari lintasan inventaris yang berhasil. Gunakan path relatif bertanda / dan pencocokan nama persis. Jangan buka file baru, akses paket terinstal, menjalankan konfigurasi atau mencocokkan nama belakang secara global. Bila lebih dari satu modul cocok, biarkan unresolved. Jangan membuat edge ke kandidat sementara.

- Python mengenali import absolut dari root terpilih, titik relatif dari direktori modul, `.py`, `.pyi`, initializer paket, submodul, alias dan penerusan lewat import bernama. Import biasa bertanda module_import direct atau root. Bentuk `import pkg.sub` mengarah ke submodul dan mengikat nama lokal pkg. Pencarian nama pada modul memakai deklarasi langsung dan import dalam lingkup itu. Daftar `__all__` tidak membatasi import bernama. Star Python tetap unresolved.
- TypeScript dan TSX mendukung path relatif, index, penggantian ekstensi JS yang umum, nama default yang memiliki deklarasi, namespace, import efek samping, ekspor lokal, re-export bernama serta `export *` kecuali default. Ekspor eksplisit diprioritaskan. Kandidat berbeda dari dua star tetap ambigu. Pencocokan tidak memeriksa kesesuaian tipe.
- Alias TS memakai tsconfig.json terdekat dalam inventaris. Baca JSON dengan komentar dan koma penutup. Gunakan compilerOptions.paths dengan pemetaan persis atau satu * dan awalan terpanjang. BaseUrl hanya menjadi basis substitusi yang dikonfigurasi. Jika dua kandidat ada, jangan pilih berdasarkan urutan array. Konfigurasi rusak atau extends membuat alias tak terselesaikan. Import relatif tetap dapat diproses. Bukti konfigurasi merujuk ke seluruh file tanpa menyimpan isi mentahnya.

| Nilai graph | Makna |
|---|---|
| imports dan exports dengan specifier | module_id bila modul langsung diketahui. target hanya bila tujuan akhir unik. Pada kegagalan, unresolved_reason mengacu ke alasan yang sama di unresolved. Status binding tetap menunjukkan asal sintaks |
| edges | declares tetap EXTRACTED. imports dan reexports dari ID lingkup ke ID simbol akhir atau modul diberi INFERRED, method local-1, reason unique_static_binding. Gabungkan bukti terurut dari import, konfigurasi, perantara dan deklarasi untuk tuple sama. Alias lokal tetap terpisah pada binding |
| cycles | Daftar terurut kelompok modul yang saling terjangkau, termasuk self-loop. Gunakan module_id langsung meski simbol akhir gagal ditemukan. Urutan ID dalam grup tidak menyatakan urutan eksekusi |
| unresolved | UNKNOWN dengan alasan dan bukti tanpa target rekaan. Contoh alasan meliputi missing_module, external_or_missing, missing_symbol, ambiguous_module, ambiguous_symbol, outside_root, unsupported_config, wildcard_import, anonymous_export, reexport_cycle dan resolution_limit |

Resolusi dibatasi per binding hingga 64 langkah pencarian simbol dalam satu jalur dan 2.048 kunjungan binding, termasuk cabang star. Kelompok siklus dicari secara iteratif. Kegagalan resolusi lokal tetap memungkinkan snapshot dengan keterbatasan tercatat. Kegagalan parser mengikuti P2.1. Hasil statis tidak membuktikan panggilan atau perilaku runtime.

### Kueri graph dan pemanggil · P2.3

[Helper kueri](../skills/read-codebase/scripts/graph_query.py) membaca database proyek lewat transaksi mode=ro. Gunakan snapshot aktif di lane saat ini atau ID eksplisit `--at` di akhir permintaan. ID eksplisit boleh menunjuk lane lain dalam proyek yang sama. Field active mengikuti lane saat ini. Field lane dan snapshot mengidentifikasi versi yang dibaca. Jangan memindai ulang, memuat paket parser, mengubah run atau memindahkan pointer. Gunakan --root dan --output yang sama dengan read.

| Permintaan setelah /read-codebase | Hasil |
|---|---|
| `graph` | Pratinjau simpul menurut modul, nama lalu ID dan edge yang kedua ujungnya tampil |
| `graph search "load"` | Substring nama atau path modul tanpa membedakan kapitalisasi. ID utuh juga diterima. Daftar kosong sah |
| `graph callers "service/store.py::fetch_rows"` | Pemanggil langsung dari edge calls yang masuk. Satu edge bisa memiliki beberapa lokasi panggilan |
| `graph neighbors "list_tickets"` | Edge masuk dan keluar satu langkah dari semua jenis dengan arah asli |
| `graph path "dashboard" "fetch_rows" --depth 3 --at S001` | Satu [jalur terpendek terarah](verification/P2.3/example/path.md) lewat semua jenis edge. Perhatikan jenis relasi saat menafsirkan hasil |
| `graph export --at S001` | Seluruh objek graph dalam data.graph. Lihat [contoh ekspor mandiri](verification/P2.3/example/graph.json) |

Selector untuk callers, neighbors dan path menerima ID stabil, nama terkualifikasi, nama pendek unik atau `path/modul::nama` secara persis. Kegagalan memberi SYMBOL_NOT_FOUND atau AMBIGUOUS_SYMBOL. Jangan memilih hasil pertama untuk nama ganda. Gunakan search untuk menemukan ID. Satu permintaan dikirim utuh ke --request atau ke stdin dengan --request -. Setiap operand teks memakai kutip JSON.

**Batas hasil.** Overview, search, callers dan neighbors menerima --limit sebelum --at, default 30 dan maksimum 100. Batas berlaku pada jumlah simpul untuk overview dan search serta jumlah edge untuk callers dan neighbors. Overview juga membatasi edge. Path memakai BFS, kunjungan ulang dicegah, default enam langkah, maksimum 12 dan anggaran 10.000 pemeriksaan edge. Path berisi ID menurut urutan perjalanan atau null bila tidak ditemukan. Awal dan akhir sama menghasilkan satu ID. Truncated menandai pemangkasan hasil atau pencarian. Unresolved menampilkan sampel untuk simpul terpilih dengan unresolved_truncated terpisah. Totals menghitung seluruh snapshot. Kueri terbatas tetap memuat dan memvalidasi objek graph penuh di memori.

**Bukti panggilan.** Profil structural baru memakai extractor syntax-3, evidence lines-2 dan calls direct-1. Edge calls berstatus INFERRED wajib memiliki bukti dengan role call pada modul pemanggil. Simpan deklarasi tujuan dan bukti import bila dipakai. Gabungkan bukti menurut tuple source, kind dan target. ID simpul tidak memuat posisi baris. Hubungkan nama fungsi langsung pada lingkup leksikal serta akses namespace modul sederhana bila unik. Parameter yang menutupi nama, pemanggilan dinamis, target tipe atau target belum terbukti tidak menghasilkan calls. Cakupan tidak meliputi seluruh perilaku dinamis, callback anonim, dekorator atau dispatch metode. Hasil kosong tidak membuktikan fungsi tidak pernah dipanggil.

**Penyimpanan.** Ekspor standar menghasilkan JSON pada stdout. Opsi CLI terpisah --save-graph hanya untuk graph export, membuat `<data>/<project>/exports/<snapshot>/graph.json` dengan schema, project, lane, snapshot, profile, coverage, graph_hash dan graph. File memakai ID bukti lokal dalam konteks proyek dan snapshot pembungkus. Tolak folder versi yang sudah ada dengan EXPORT_EXISTS. --format markdown pada export memerlukan --save-graph dan menghasilkan ringkasan. Periksa folder bila EXPORT_FAILED. Jangan hapus atau timpa secara otomatis.

**Kompatibilitas.** Tanpa versi aktif gunakan NO_BASELINE. ID eksplisit hilang menghasilkan SNAPSHOT_NOT_FOUND. Profil inventory menghasilkan GRAPH_UNAVAILABLE. Graph P2.1 dan P2.2 tetap dapat dicari dan diekspor, dengan batas kemampuan. Callers pada versi tanpa ekstraksi panggilan menghasilkan CALLS_UNAVAILABLE. Tolak objek rusak sebelum mengekspor. Jangan memperbarui versi lama di tempat.

### Diagram sistem dan modul · P4.1

`/read-codebase architecture` memakai versi aktif pada lane saat ini. `/read-codebase architecture --at S001` memilih versi eksplisit di proyek yang sama. CLI mengembalikan JSON atau Markdown melalui `--format markdown`. Pemeriksaan graph, kesalahan saat memilih versi dan keterbatasan profil lama mengikuti P2.3. Query hanya membaca indeks serta metadata Git lokal. Tidak ada pemindaian sumber, penulisan laporan, pemanggilan renderer atau akses jaringan. Tolak `--save-reports`, `--save-graph` dan `--profile`.

`operation=architecture` mengembalikan `data.snapshot` dan `data.lane` untuk diagram. `active` mengacu ke `current_lane` yang mungkin berbeda. `graph_hash`, `coverage`, `profile` dan `totals` berasal dari snapshot pilihan. Kedua tampilan menggunakan referensi graph yang telah divalidasi.

| Bagian | Makna |
|---|---|
| `views.system` | Satu simpul per folder pertama pada path modul. Titik mengelompokkan file di root. Kelompok ini tidak menetapkan batas layanan atau deployment |
| `views.modules` | Satu simpul per file yang punya simpul module, termasuk file tanpa relasi. Path lengkap di `nodes[].path` |
| `nodes` | ID lokal, label tampilan, jumlah modul, jumlah dependensi internal dan jumlah catatan unresolved. ID D dan M dapat berbeda antarversi |
| `links` | Satu panah per pasangan terarah. `counts` menghitung edge graph menurut imports, reexports dan calls ke target akhir. Status INFERRED. Satu edge dapat memiliki banyak lokasi pemanggilan. Deklarasi dan unresolved tidak menghasilkan panah |
| `examples` dan `evidence` | Setiap baris menyimpan ID sampel bukti. Gunakan daftar evidence untuk path, simbol, baris inklusif dan hash file pada versi itu. P1 dan seterusnya menunjuk urutan evidence mulai dari satu. Untuk seluruh bukti dan binding perantara gunakan graph export dengan ID sama |
| `mermaid` dan `table` | Dua representasi dari baris yang sama. Markdown menyertakan keduanya dan direktori bukti bersama. Graph struktural kosong menghasilkan mermaid null dan keterangan teks. Profil inventory menghasilkan GRAPH_UNAVAILABLE |

Kedua tampilan diurutkan berdasarkan path dan dibatasi secara terpisah hingga 30 simpul dan 60 pasangan yang kedua ujungnya terlihat. `totals.nodes` dan `totals.links` pada tiap tampilan menghitung semua simpul dan pasangan sebelum pembatasan. `truncated` di tingkat data menyatakan ada tampilan yang dipangkas. Ketiadaan panah pada pratinjau terbatas tidak membuktikan ketiadaan dependensi. Tampilan tetap memuat graph penuh untuk validasi dan pengelompokan.

Path hanya digunakan sebagai data. Karakter selain huruf, angka, spasi, titik, garis bawah, tanda hubung dan garis miring ditampilkan dengan kode heksadesimal di antara dua tanda tambah. Label path panjang dipendekkan ke 72 karakter dan menandai `shortened`. Tabel bukti menampilkan hingga 120 karakter awal simbol. JSON mempertahankan path dan simbol asli pada bukti. Jangan menggunakan label untuk membuka file, menyusun perintah atau menautkan ke baris versi lain.

Lihat [contoh S001](verification/P4.1/example/S001.md), [contoh S003](verification/P4.1/example/S003.md) dan [hasil P4.1](verification/P4.1/RESULTS.md).

### Viewer HTML offline · P4.2

`--save-viewer` adalah opsi CLI eksplisit untuk `--request "/read-codebase architecture [--at S001]"` atau diff dua versi pada P4.3. Kurung siku menunjukkan bagian opsional. Opsi hanya boleh muncul sekali. Tolak penggunaan bersama `--check`, `--save-graph`, `--save-reports`, `--profile` atau aksi lain. Tanpa opsi ini, aturan baca saja P4.1 tetap berlaku.

Setelah validasi graph lengkap, tulis satu `<data>/<project>/reports/<snapshot>/graph.html`. Pertahankan laporan Markdown dan JSON yang sudah ada. Jangan mengikuti link direktori, menimpa file, membuka browser otomatis, menulis sumber atau mengubah indeks. JSON memberi `data.viewer` relatif terhadap direktori proyek dalam penyimpanan eksternal. Markdown menyebut path yang sama. Konflik nama menghasilkan EXPORT_EXISTS. Bila EXPORT_FAILED, periksa kemungkinan sisa file yang belum lengkap. Jangan hapus otomatis.

HTML memuat identitas proyek, snapshot, lane, profil, hash graph dan graph lengkap. Data diserialisasi sebagai JSON dengan karakter pembuka tag di-escape. Kode JavaScript paket diizinkan dengan hash CSP. Seluruh label dimasukkan sebagai teks. Viewer tidak mengambil kode sumber, font, telemetri atau aset eksternal. File tetap privat karena memuat nama, path dan bukti. Perlakukan hanya keluaran tepercaya sebagai HTML yang boleh dibuka.

Diagram mengelompokkan simbol per modul dan menggabungkan dependency antarmodul menurut arah. Pratinjau keseluruhan menampilkan maksimal 80 modul sekaligus. Daftar memuat seluruh hasil. Pencarian mencocokkan sebagian path dan nama deklarasi tanpa membedakan kapitalisasi. Filter memakai nama folder terdekat yang dikenali sebagai perkiraan frontend, backend, data atau worker. Sisanya masuk Other. Panel bukti memakai data satu versi, termasuk detail di luar filter. Lokasi historis tidak membuka file kerja terkini. Lihat [pengujian P4.2](verification/P4.2/RESULTS.md) dan [contoh S003](verification/P4.2/example/graph.html).

### Pembandingan visual · P4.3

Jalankan `--request "/read-codebase diff S001 S003" --save-viewer` untuk menyimpan `reports/S001-S003/graph.html` relatif terhadap direktori data proyek. Urutan ID menentukan arah awal. JSON menyertakan `data.viewer` dan Markdown menyebut lokasi yang sama. Hanya kedua ID itu yang dimuat melalui transaksi pembaca P3. Ekspor tidak memindai sumber, memindahkan pointer, membuat versi atau menimpa file. Sifat privat dan aturan penulisan P4.2 tetap berlaku. HTML menyertakan dua graph lengkap dan perubahan file, termasuk nama yang dihapus.

| Kondisi | Hasil |
|---|---|
| Tanpa `--save-viewer` | Perilaku diff P3 tetap berlaku, termasuk perbandingan ID yang sama dan inventory |
| Dua ID berbeda, profil structural sebanding | Keluar 0. Tampilkan perbandingan berarah dan dua tampilan tunggal |
| Dua profil structural berbeda, ada perbandingan terbatas | Keluar 2, LIMITED_COMPARISON. Ekspor kedua tampilan tunggal dan perubahan file yang dapat dibandingkan. Nonaktifkan overlay dan tampilkan alasan |
| ID identik saat ekspor, versi hilang, inventory, indeks rusak, cakupan berubah tanpa irisan atau file sudah ada | Keluar 1. INVALID_ARGUMENT, SNAPSHOT_NOT_FOUND, GRAPH_UNAVAILABLE, INDEX_CORRUPT, INCOMPATIBLE_SNAPSHOT atau EXPORT_EXISTS sesuai penyebab |

`versions` dalam HTML mengikuti urutan permintaan. `delta` memakai hasil `comparison.compare`. Daftar `files` dan `reasons` dipertahankan. Bila perbandingan struktural tersedia, `modules` memetakan path ke added, removed atau modified. Prioritaskan kehadiran modul. Bila modul tetap ada, perubahan simbol atau edge keluar menandainya berubah. `links` berisi pasangan path berarah dan status perubahan. Bila pasangan tetap ada tetapi fakta relasinya berubah, statusnya modified. Pergeseran bukti saja masuk hitungan `evidence_changes`. Perpindahan file yang disimpulkan dari isi tetap ditandai sebagai dugaan rename pada daftar file. Di graph, path lama dan baru merupakan simpul berbeda.

Swap membalik status penambahan dan penghapusan serta arah perbandingan file. Arah panah dependensi tetap mengikuti sumber ke target. Legenda menghitung seluruh modul pada pasangan. Overlay menyatukan posisi berdasarkan path. Bukti selalu berasal dari satu sisi, tanpa menyambung rantai antarversi. Simbol unresolved tetap tanpa panah rekaan. Lihat [contoh penuh](verification/P4.3/example/graph.html), [cakupan berbeda](verification/P4.3/example/limited.html) dan [hasil uji](verification/P4.3/RESULTS.md).

### Keterbacaan dan bukti historis · P4.4

Jika hasil filter melebihi 16 modul atau jumlah panah pratinjau melebihi nilai terbesar antara 10 dan dua kali jumlah modul yang ditampilkan, Graph membuka tampilan tetangga langsung. Satu halaman memuat modul terpilih, maksimal tiga tetangga di kiri dan tiga di kanan. Relasi dua arah memakai satu slot di kanan dan dua panah. Pilih tetangga untuk memusatkan graph padanya. Gunakan Show overview untuk melihat antarhubungan lainnya atau List untuk seluruh hasil. Batas ini hanya berlaku pada tampilan. Graph tersimpan tetap lengkap.

Dalam Compare, jika hanya satu sisi cocok dengan pencarian pada modul terpilih, tampilkan bukti sisi tersebut. Pertahankan sisi pilihan saat beralih antara Graph dan List selama masih cocok. Tombol snapshot utama memilih satu versi secara eksplisit. Perubahan nama file tetap berupa inferensi. Jangan mengarahkan baris historis ke file kerja, termasuk saat path lama digunakan kembali. Lihat [uji browser dan bukti P4.4](verification/P4.4/RESULTS.md).

### Penelusuran frontend · P5.1

Gunakan `/read-codebase frontend` untuk versi aktif atau `/read-codebase frontend --at S001` untuk versi tertentu. Query memakai indeks eksternal dan identitas Git lokal. Tidak ada pemindaian ulang, ekspor, eksekusi kode atau permintaan jaringan. Format bawaan JSON. `--format markdown` menampilkan hingga sepuluh contoh rantai dan 100 fakta. `--save-viewer`, `--save-graph`, `--save-reports` dan `--profile` tidak berlaku pada query ini.

Saat parsing TS/TSX, `profile.parser.frontend=tsx-1` menandai dukungan ekstraksi. `graph.frontend` menyimpan observasi dengan `source`, jenis, status, ID bukti dan `target` jika terhubung. Cache menyimpan sintaks per file. Resolver mengikat ulang nama setelah semua impor dan ekspor diperiksa pada setiap read dan update. Perubahan profil memicu pembacaan penuh. Query terhadap versi TS lama mengembalikan `FRONTEND_UNAVAILABLE`. Inventory memberi `GRAPH_UNAVAILABLE`. Graph struktural tanpa berkas TS dapat menghasilkan daftar kosong.

| Keluaran | Interpretasi |
|---|---|
| `data.facts` | Observasi ditambah relasi calls yang dapat dijangkau dari kandidat UI. Urutan menurut berkas dan posisi, tanpa klaim urutan runtime. |
| `nodes` dan `evidence` | Cocokkan ID simbol dan bukti terhadap snapshot yang sama. Bukti frontend memakai path, hash file dan rentang baris inklusif. Impor, deklarasi dan lokasi panggilan dapat menyertai satu fakta. |
| `route`, `component`, `renders` | Kandidat dari konvensi app/page.tsx, pages, JSX Route dan fungsi pemilik JSX. Path file dapat memuat parameter seperti [id]. Pendaftaran runtime belum diperiksa. |
| `event`, `state`, `field`, `form`, `validation`, `guard` | Kaitan statis handler, pasangan useState, nilai field, atribut batasan dan kondisi keluar awal. `form_at` dan `element_at` berisi baris dan kolom byte UTF-8 berbasis satu di file yang sama. |
| `request` | Kandidat klien HTTP. `method` dan `path` dapat bernilai null. `unknown` mencantumkan bagian yang belum diketahui. Nilai environment, header, body, authority, query dan fragment tidak diperlukan. Simpan pola path yang diizinkan sebagai data privat. |
| `via` | Indeks berbasis nol ke facts untuk satu jalur terpendek dari route menuju pemilik request, diikuti fakta request itu sendiri saat membaca. Null berarti jalur tidak tersedia. `via_truncated` menandai batas 32 langkah. `linked_to_ui` juga dapat benar untuk komponen yang belum diketahui route-nya. |

EXTRACTED menandai sintaks langsung. INFERRED menandai hubungan statis atau konvensi. UNKNOWN menandai binding atau path yang belum dapat dipastikan. `diff` P3 tetap membandingkan struktur inti. Untuk menelusuri perubahan UI, ambil dua view terpisah. Lihat [contoh tiket](verification/P5.1/example/frontend.md) dan [cakupan pengujian](verification/P5.1/RESULTS.md).

### Registrasi backend · P5.2

`/read-codebase backend` memakai snapshot struktural aktif di lane saat ini. `/read-codebase backend --at S001` memilih ID eksplisit dari proyek yang sama tanpa membaca ulang file sumber. Gunakan `--format markdown` terpisah untuk pratinjau. Opsi profil, ekspor graph, laporan dan viewer tidak berlaku pada query ini. Inventory menghasilkan GRAPH_UNAVAILABLE dan versi Python lama tanpa dukungan menghasilkan BACKEND_UNAVAILABLE. Proyek tanpa .py dapat memberi hasil kosong. Perubahan profil saat update memicu ekstraksi penuh.

Profil struktural mencantumkan `parser.backend=fastapi-1` meski belum ada file Python. Daftar `graph.backend` memuat fakta dari sintaks Python. Update pertama dari profil struktural sebelum P5.2 memerlukan parse penuh sekali, termasuk untuk proyek tanpa Python. Sesudah itu, penambahan file Python pertama atau penghapusan terakhir tidak mengubah profil. Resolusi referensi lintas file dilakukan kembali saat update, termasuk alias dan impor modul setempat yang didukung. Kode proyek tidak dieksekusi. Skema graph inti dan perbandingan struktur P3 tetap berlaku. Bandingkan kontrak HTTP secara manual dari dua view.

| Keluaran JSON | Makna |
|---|---|
| `endpoints` | Satu entri per kandidat registrasi dan method. ID berasal dari hash identitas aplikasi `modul::variabel`, method dan pola path. Perubahan baris tidak mengubah ID. Dua layanan dengan URL sama memiliki ID berbeda. Duplikat dalam satu layanan memakai ID sama dan `duplicate=true` tanpa memilih pemenang. |
| `via` | Indeks berbasis nol ke `facts` pada respons yang sama. Urutan aplikasi, pasangan include dan router, lalu route. Prefix digabung dari luar ke dalam dengan pola path handler. Path atau method dinamis tidak diterka. |
| `middleware` dan `error_handlers` | Indeks registrasi pada aplikasi terkait. Tidak membuktikan urutan eksekusi atau jenis error yang benar-benar diproses. |
| `dependencies`, `calls` dan `checks` | Indeks dependency, relasi pemanggilan statis dari graph dan indeks pemeriksaan dalam fungsi terkait. Role menyimpan operator. `condition` merujuk ID bukti pembanding untuk raise langsung pada cabang `then` atau `else` yang didukung. |
| `facts`, `nodes` dan `evidence` | `source`, `owner` dan `target` bila ada merujuk node. `site` menunjuk bukti utama dalam file sumber. `scope` mengikat dependency ke bukti registrasi. `evidence` per fakta mencakup ID bukti, termasuk pengikatan lintas file bila tersedia. |
| `unresolved` | `fact` merujuk indeks fakta. Periksa alasan seperti prefix belum diketahui, router tanpa jalur registrasi yang terdeteksi, fungsi belum terselesaikan, atau siklus. |
| `truncated` | Batas 32 tingkat termasuk aplikasi, 4.096 kunjungan relasi registrasi, 1.000 kandidat endpoint serta 128 simpul dan 512 panggilan dalam penelusuran satu handler. Pratinjau Markdown membatasi 50 registrasi, 30 fakta per kelompok dan 50 unknown. |

Status EXTRACTED menyatakan sintaks langsung, INFERRED menyatakan hubungan kandidat dan UNKNOWN berarti bukti belum cukup. Lihat [contoh dua layanan](verification/P5.2/example/backend.md) dan [hasil P5.2](verification/P5.2/RESULTS.md).

### Deklarasi dan akses data · P5.3

`/read-codebase database` memilih snapshot struktural aktif dan `/read-codebase database --at S001` memilih versi eksplisit. Query hanya membaca indeks skill dan identitas Git lokal. Tidak ada akses ke database aplikasi, Redis, variabel rahasia atau program migrasi. Opsi `--profile` dan flag ekspor tidak berlaku. `--format markdown` membatasi pratinjau ke 50 fakta per bagian. JSON memuat seluruh fakta yang dikenali.

Versi `parser.database=python-data-1` berlaku tetap di semua profil struktural. Update pertama dari profil lama melakukan parse penuh sekali dengan PROFILE_CHANGED. Query pada profil struktural lama memberi DATABASE_UNAVAILABLE. Inventory memberi GRAPH_UNAVAILABLE. Daftar kosong berarti tidak ada pola yang dikenali dalam cakupan. `live_schema` selalu null.

| Keluaran | Arti |
|---|---|
| `graph.database` | Fakta tersimpan dalam objek graph terverifikasi. Resolver mengikat ulang nama model dari cache sintaks setiap read atau update. |
| `data.facts` | Fakta diurutkan menurut file, rentang baris dan jenis. `counts` menghitung jenis fakta. `unresolved[].fact` adalah indeks berbasis nol pada hasil query yang sama. |
| `source`, `target`, `site` dan `evidence` | Node asal adalah kelas, fungsi atau modul. Target opsional adalah model terhubung. Site merujuk bukti utama. Daftar evidence dapat memuat deklarasi model, kolom dan binding impor. Gunakan ID hanya dalam snapshot yang sama. |
| `model`, `column`, `foreign_key`, `relationship` | Deklarasi ORM, nama kolom, primary key eksplisit dan kandidat hubungan. Foreign key memerlukan kecocokan tabel dan kolom unik. Hubungan ORM tidak membuktikan keberadaan constraint fisik. |
| `migration` | Operasi Alembic di fungsi upgrade atau downgrade. Arah, tabel, kolom dan referensi yang didukung berasal dari kode. Riwayat penerapan dan urutan revisi aktual tidak diketahui. |
| `read`, `write`, `statement` | Kandidat dari session yang dikenali. Pembuatan objek statement saja tidak dihitung sebagai eksekusi. Statement dinamis atau tidak didukung diberi UNKNOWN. Tidak menyimpan teks SQL, nilai parameter atau isi baris sebagai bagian dari fakta. |
| `transaction` dan `cache` | Titik begin, begin_nested, flush, commit, rollback, beberapa operasi Redis serta dekorator cache functools. Flush tidak membuktikan commit. Cache aplikasi terpisah dari cache sintaks internal skill. |

EXTRACTED menunjukkan deklarasi langsung, INFERRED menunjukkan pengikatan atau kandidat akses dan UNKNOWN menunjukkan informasi yang belum terselesaikan. Gunakan dua query untuk membandingkan versi. Diff P3 belum membandingkan skema. Lihat [laporan S001](verification/P5.3/example/database.md) dan [hasil P5.3](verification/P5.3/RESULTS.md).

### Event, worker dan layanan eksternal · P5.4

`/read-codebase events` membaca snapshot struktural aktif. Gunakan `/read-codebase events --at S001` untuk versi tertentu. Tidak ada pemindaian ulang atau koneksi ke layanan. JSON mencakup semua fakta yang dikenali. `--format markdown` menampilkan maksimal 50 fakta dan 50 pasangan. Opsi ekspor dan `--profile` tidak berlaku saat kueri.

`parser.events=python-events-1` melekat pada profil struktural. Update pertama dari profil lama melakukan parse penuh sekali dengan PROFILE_CHANGED. Snapshot struktural lama memberi EVENTS_UNAVAILABLE, inventory memberi GRAPH_UNAVAILABLE. Daftar kosong hanya berarti tidak ditemukan pola yang didukung.

| Field | Makna |
|---|---|
| `graph.events` | Fakta statis Python dari sintaks per berkas, diikat ulang sesudah resolusi impor pada tiap read atau update. Tidak ada edge calls lintas antrean. |
| `facts` | Urutan lokasi dalam respons. Jenis app, publish, consumer, retry dan external. EXTRACTED untuk sintaks langsung, INFERRED untuk hubungan hasil resolusi, UNKNOWN untuk nilai yang tidak dapat dipastikan. |
| `nodes` dan `evidence` | Cari `source` dan bila tersedia `target` di nodes. `site` merujuk bukti utama dengan role events, path, hash dan rentang baris inklusif. Pakai ID simbol untuk menyambungkan handler backend ke lokasi publish dalam versi yang sama. |
| `candidates` | `publisher` dan `consumer` adalah indeks berbasis nol di facts respons ini. Pasangan INFERRED memuat alasan dan gabungan bukti kedua sisi. Jangan pakai indeks ini di versi lain. |
| `unresolved` | `fact` dan `reason` mencatat nama dinamis, antrean dinamis atau berbeda, referensi task yang hilang, consumer tidak ditemukan atau ambigu dan URL yang tidak diketahui. |
| `delivery` dan `consumption` | Selalu null. Konfigurasi retry dan panggilan HTTP juga belum membuktikan eksekusi. |

Untuk `publish` dan `@consume` dari modul bernama broker, cocokkan namespace impor dan topik literal. Untuk Celery, ikuti referensi task melalui `delay` atau `apply_async`. Untuk `send_task` cocokkan ID deklarasi aplikasi dan nama task eksplisit. Tolak pasangan jika kandidat ganda, tujuan dinamis atau dua queue eksplisit tidak sama. `delay` memperlakukan argumen sebagai payload. Deklarasi consumer dapat berdiri sendiri.

Ekstraktor menyimpan label topik dan queue terbatas serta metode dan hostname HTTP(S) literal dari panggilan langsung requests/httpx. Jangan menyimpan isi pesan, URL broker, userinfo, header, path atau query HTTP dari panggilan tersebut. Nama host dan label tetap dapat bersifat privat. Periksa sebelum membagikan ekspor. Bandingkan dua kueri events untuk perubahan antarversi. Diff P3 tetap berfokus pada struktur inti. Lihat [contoh S001](verification/P5.4/example/events.md) dan [hasil P5.4](verification/P5.4/RESULTS.md).

### Laporan lintas lapisan · P5.5

`/read-codebase layers` memilih snapshot struktural aktif. `/read-codebase layers --at S001` memilih versi eksplisit. Helper memverifikasi satu graph, lalu membangun empat tampilan di memori tanpa scan, perubahan indeks atau akses jaringan. Tidak ada perubahan format snapshot. Inventory memberi GRAPH_UNAVAILABLE. Jika suatu ekstraktor tidak tersedia, pertahankan kode kesalahan lapisan yang bersangkutan. Jangan menggabungkan bukti dari snapshot berbeda untuk mengisi kekosongan.

| Field JSON | Cara membaca |
|---|---|
| `layers` | Frontend, backend, database dan events memiliki daftar fakta dan indeks internal masing-masing. `nodes` dan `evidence` di tingkat atas menggabungkan ID dari keempat tampilan. Bukti memuat path, rentang baris dan hash file versi terpilih. |
| `clients` | `request` menunjuk fakta frontend. `contract` bernilai null atau indeks kontrak berstatus INFERRED. `reason` membedakan request dinamis, terlepas dari UI, rute tidak dikenal, ambigu, indikasi mock dan hasil backend terpotong. |
| `contracts` | Satu baris per registrasi FastAPI. `endpoint` menunjuk `layers.backend.endpoints`. ID A0 di Markdown berarti indeks 0. `calls` berisi indeks panggilan yang dijangkau dari handler pada endpoint itu. Indeks `data` dan `events` merujuk daftar fakta database dan event. `request_schema` dan `response_schema` selalu null. |
| `permissions` pada kontrak | `role` dan `error` menunjuk fakta backend dengan bukti kondisi yang sama. `branch` membedakan then dan else. Pemeriksaan di dependency atau middleware dapat terlihat tanpa menjadikan operasi data mereka bagian dari isi handler. |
| `diagrams.erd` | Maksimal 40 foreign key dengan kedua kolom terikat. `relations` menunjuk fakta database. Diagram Mermaid memakai panah dari kolom pemilik foreign key ke kolom rujukan tanpa asumsi kardinalitas. |
| `diagrams.sequence` | Satu contoh dari route UI melalui event ke request, kandidat endpoint unik dan akses model lewat pemanggilan statis. `access` merujuk fakta database. Kondisi yang diketahui ditunjukkan sebagai catatan. Tidak ada inferensi urutan operasi lain atau pengiriman pesan. |

Semua indeks dimulai dari nol dan hanya berlaku dalam respons itu. Pencocokan kandidat memerlukan method dan path literal identik setelah prefix backend diterapkan. Dua registrasi yang sama, potensi tumpang tindih dengan template yang dikenali atau batas traversal backend mencegah pemilihan otomatis. Origin, rewrite, identitas layanan tujuan dan eksekusi tetap belum terverifikasi. Filter path mock bersifat heuristik. Nama file tidak dapat membuktikan apakah kode pernah dijalankan.

Jika bukti kurang, `mermaid` bernilai null disertai `reason`. Gunakan tabel sebagai alternatif. Setiap kontrak memuat paling banyak 100 lokasi gabungan data dan event. Periksa `truncated` dan batas tiap tampilan. `--format markdown` menampilkan hingga 50 entri per tabel, 10 cabang per registrasi dan label ringkas. JSON menyertakan fakta tiap lapisan termasuk yang tidak terkait handler. Opsi ekspor dan `--profile` tidak berlaku pada kueri ini. Lihat [laporan tiket](verification/P5.5/example/layers.md) dan [verifikasi P5.5](verification/P5.5/RESULTS.md).

### Penelusuran flow dan pembacaan deep · P6.1

`/read-codebase deep` membuat snapshot baru melalui pembacaan penuh dengan `profile.depth=deep` dan `parser.control=control-1`. Berikan `--save-reports` untuk ekspor INDEX.md dan report.json ke folder eksternal. Jangan gabungkan deep dengan `--profile`, `--at` atau ekspor graph/viewer. Data tambahan `graph.control` disusun dari AST pada lintasan verifikasi dan disimpan bersama graph. Fakta kontrol masuk cache sintaks per file. Perhitungan alur dilakukan sebelum publikasi. Kegagalan parsing meninggalkan snapshot aktif sebelumnya.

`/update` mewarisi deep dari versi aktif pada lane yang sama. Pembaruan dapat menggunakan ulang sintaks, lalu mengikat ulang relasi dan menghitung ulang alur. `/read` tetap menghasilkan inventory secara default. Perubahan kedalaman menghasilkan `profile_changed` saat pembacaan dan `LIMITED_COMPARISON` saat diff. Dua versi deep sebanding memakai aturan diff struktur inti. Bandingkan alur dengan dua kueri eksplisit untuk melihat perubahan keputusan atau field.

`/read-codebase flow "Daftar tiket" --at S001` memakai satu snapshot tersimpan. Tanpa `--at` pilih versi aktif. Kueri tidak menyimpan operand, menjalankan source, menghubungi layanan, memindai ulang atau membuat run. Inventory menghasilkan GRAPH_UNAVAILABLE. Profil structural yang memiliki ekstraktor P5 mendukung alur terbatas dengan gap `structural_only`. Profil lama yang tidak didukung mempertahankan diagnostik lapisan terkait.

| Hasil | Semantik |
|---|---|
| `candidates` dan `matches` | Registrasi FastAPI, maksimal 20 kandidat ditampilkan. Pencarian eksplisit memakai method dan path, path, ID atau nama handler, layanan diikuti method dan path, nama simbol UI yang terhubung, event UI atau topik. Frasa sederhana dicocokkan lewat token method, path dan handler. Tidak ada pemilihan berbasis kemiripan bebas. |
| `reason` | `no_match`, `ambiguous_flow` dan `incomplete_catalog` menghasilkan daftar flows kosong dengan status kueri ok. Gunakan nama layanan seperti `desk/api.py::app POST /tickets` untuk membedakan aplikasi. Deep tanpa endpoint yang dikenali menghasilkan `no_supported_endpoint`. |
| `flows` | Deep memproyeksikan maksimal 20 registrasi pertama dalam urutan deterministik. Kueri flow mencari di seluruh katalog yang tersedia dan hanya menampilkan satu hasil unik. Identitas titik masuk terdiri dari service, method, path dan handler. |
| `steps` | Rantai kandidat dari UI jika tersedia, registrasi, dependency serta penelusuran panggilan handler dan efek samping. Urutan bersifat statis. Operasi pada baris yang sama dan jalur kondisional tidak menjamin urutan runtime. |
| `alternatives` | Guard UI, perbandingan role, hasil cabang sederhana, error HTTP, catch dan rollback yang dikenali. Urutan daftar hanya untuk referensi. Pemeriksaan status di klien tidak membuktikan asal respons. |
| `async_candidates` | Kandidat worker beserta bukti publish dan deklarasi consumer. Eksekusi, pengiriman dan konsumsi bernilai null. Tidak ada langkah menunggu worker sebelum respons. |
| `site` dan `evidence` | Tiap item memuat ID bukti utama dan daftar bukti pendukung. Cocokkan dengan `data.evidence` untuk kueri atau `data.graph.evidence` untuk deep dan update deep. Nomor baris inklusif. Markdown menampilkan awalan hash file. JSON memuat hash penuh. |
| `gaps` dan `truncated` | Laporkan celah per alur serta batas di tingkat laporan. Penelusuran berhenti pada siklus, pemanggilan ulang target, kedalaman 12 atau 96 fungsi. Batas tiap daftar langkah 96. Batas backend dan lapisan P5 juga berlaku. |

Lihat [daftar tiket](verification/P6.1/example/tickets.md), [form pembuatan tiket](verification/P6.1/example/form.md) dan [verifikasi P6.1](verification/P6.1/RESULTS.md).

### Dampak usulan perubahan · P6.2

`/read-codebase impact "service/store.py::fetch_rows"` memilih snapshot aktif. Tambahkan `--at S001` untuk memilih satu versi eksplisit. Kueri menggunakan graph tersimpan pada profil structural atau deep. Kueri tidak memindai ulang, mengubah indeks, menjalankan aplikasi atau menjalankan tes. Gunakan `--format markdown` secara terpisah untuk pratinjau. Jangan sertakan `--profile` atau opsi ekspor.

Operand adalah nama simbol, nama lengkap dalam modul, path modul relatif, `modul::nama` atau ID node. Pencocokan sama dengan graph callers. Gunakan graph search pada versi yang sama untuk mengatasi SYMBOL_NOT_FOUND atau AMBIGUOUS_SYMBOL. Inventory memberi GRAPH_UNAVAILABLE. Tanpa kapabilitas calls, hasilnya CALLS_UNAVAILABLE. Graph lama yang mendukung calls tetapi kekurangan ekstraktor P5 tetap dapat menampilkan pemanggil lokal dengan diagnostik lapisan di `gaps`.

| Field | Makna |
|---|---|
| `focus` dan `scope_size` | ID node terpilih dan ukuran cakupan. Modul dan kelas menyertakan deklarasi di dalamnya. Relasi internal antardeklarasi dalam cakupan tidak dihitung sebagai pemanggil luar. |
| `direct_callers` dan `transitive` | Hanya jalur balik dari relasi calls yang terikat. Jarak 1 atau lebih dari 1. Satu jalur terpendek per pemanggil. Pencarian melebar menolak kunjungan ulang. |
| `path`, `distance`, `kinds`, `evidence` | Urutan ID dari pemakai ke dependensi. Jarak menghitung relasi. Jenis relasi mengikuti urutan path. Gabungan bukti jalur berasal dari graph versi yang dipilih. Cocokkan dengan `nodes` dan `evidence` tingkat atas. |
| `references` dan `related` | Impor dan re-export terikat langsung ke cakupan dicatat terpisah. Pencarian kedua memperbolehkan binding data, dependency backend dan event atau render frontend. Tidak ada lompatan melalui HTTP atau broker dalam traversal lokal. |
| `contracts` | Registrasi API yang relevan dengan handler, hook, aplikasi atau pasangan klien. `client_binding` berarti usulan cek kompatibilitas dari sisi klien. Nama method dan path tidak cukup untuk memastikan tujuan jaringan. |
| `http_candidates` dan `async_candidates` | Pasangan statis dari P5, terpisah dari jalur panggilan. Routing, pengiriman dan konsumsi belum terverifikasi. Kecocokan ambigu ditahan. |
| `test_candidates` | Satu kandidat per path tes dengan bukti calls, binding atau import_only sesuai urutan prioritas. Pengenalan berdasar direktori test, tests, __tests__ dan pola nama Python atau TypeScript yang umum. `executed` bernilai null. Kesamaan nama saja tidak cukup. |
| `plan` | `status=PLANNED` dan `applied=false`. Daftar checks menyarankan pemeriksaan target, tes, kontrak dan batas komunikasi. Untuk pemeriksaan kontrak, `group` dan `index` mengacu pada daftar dalam respons yang sama, dimulai dari nol. Teks usulan bebas tidak direkam. |
| `assumptions`, `gaps`, `unresolved` dan `limits` | Pisahkan hipotesis dari bukti tersimpan. Periksa `truncated`. Tiap pencarian balik dibatasi hingga kedalaman 12, 10.000 kunjungan relasi dan 100 sumber di luar cakupan. Daftar referensi, tes, kontrak, HTTP, antrean serta unresolved dibatasi 100 per kelompok. Batas P5 juga berlaku. |

Markdown memuat hingga 20 baris tiap bagian dan 30 usulan pemeriksaan. JSON menyertakan hash lengkap dan jalur dalam batas pencarian. Kueri impact menilai skenario satu versi. Untuk perubahan yang sudah terjadi gunakan diff, lalu buka impact di tiap versi yang memiliki simbol terkait. Periksa bukti sesuai ID versi yang tercantum pada setiap jalur diff. Lihat [contoh audit](verification/P6.2/example/audit.md), [contoh penyimpanan](verification/P6.2/example/storage.md) dan [hasil P6.2](verification/P6.2/RESULTS.md).

### Pertanyaan dan verifikasi bukti · P6.3

`/read-codebase ask "Siapa boleh melihat tiket?" --budget 16384 --at S001` membaca graph structural atau deep yang tersimpan. `--budget` dan `--at` opsional, dalam urutan tersebut. Kueri tidak membaca ulang isi proyek, memanggil model, menyimpan pertanyaan atau menjalankan program. ID persis, nama simbol, `modul::nama`, path modul, registrasi endpoint dan sejumlah ungkapan Indonesia atau Inggris didukung. Gunakan `graph search` untuk memperjelas sasaran. Pertanyaan bebas di luar pola bisa menghasilkan `no_match`.

- `context` memuat `nodes`, `edges`, `facts` dan `evidence`. Anggaran menghitung byte JSON kanonis UTF-8 untuk objek tersebut saja, default 16.384. Metadata, Markdown dan token host dihitung terpisah. Setiap penambahan membawa simpul dan bukti lengkap atau dilewati. Graph penuh tetap divalidasi di memori. Kueri simbol mempertimbangkan hingga 100 relasi langsung dan menampilkan hingga 10 kandidat bila ambigu.
- `focus_kind` membedakan simbol dan endpoint. `matches` menghitung kandidat. Pertanyaan pemanggil memakai relasi calls. Pertanyaan izin memprioritaskan keputusan, dependensi dan jalur panggilan menuju pemeriksaan. `facts` membedakan langkah, alternatif dan kandidat asinkron. Gunakan `site` untuk lokasi utama dan `evidence` untuk seluruh bukti.
- `status` di dalam data menyatakan tingkat kesimpulan statis. `UNKNOWN` disertai `reason` saat pilihan atau bukti tidak cukup. `truncated` dan `gaps` membatasi jawaban. Agent merangkai jawaban dari bukti tersimpan, menyebut versi, lokasi, hash dan asumsi. Lihat [contoh aturan akses](verification/P6.3/example/access.md).

`/read-codebase verify` memakai versi aktif. `verify --at S001` membandingkan versi eksplisit dengan direktori kerja saat ini, termasuk bila lane berbeda. Berlaku juga bagi inventory. Pemeriksaan hanya baca, tanpa checkout Git, penulisan run, pemindahan pointer, perbaikan atau ekspor otomatis.

| Pemeriksaan | Interpretasi |
|---|---|
| Integritas | Validasi identitas, metadata, run, hash objek manifest, konfigurasi dan graph versi terpilih. Periksa simpul, relasi, ID bukti, hash sumber serta rentang baris bila konten masih cocok. INDEX_CORRUPT atau BROKEN_REFERENCE menghasilkan error dengan exit 1. Versi lain dan cache sintaks di luar cakupan. |
| Kesegaran | Dua pembacaan inventaris aman membandingkan hash file dan cakupan. `current` hanya menyatakan kecocokan input dalam cakupan. File baru, perubahan isi, sumber hilang atau perubahan aturan memberi `stale`. Input tidak stabil atau tidak lengkap memberi `unknown`. |
| Riwayat | `stale_evidence` menghitung bukti yang isi sumbernya tidak lagi cocok. `unavailable_sources` menampilkan hingga 100 path lama. Sumber yang dikecualikan atau hilang tidak otomatis dinyatakan terhapus. Lihat [contoh versi lama](verification/P6.3/example/history.md). |
| Konflik | Deteksi registrasi FastAPI ganda di layanan sama serta baris Markdown mandiri seperti `POST /tickets` yang metodenya berbeda dari seluruh registrasi untuk path persis tersebut. Hanya dokumen dengan hash sesuai versi yang diperiksa. Lokasi dokumen dan registrasi tersedia untuk ditinjau. Maksimal 100 temuan ditampilkan. Prosa umum, metode yang dihasilkan dinamis dan kebijakan akses tertulis tidak dinilai. Lihat [contoh konflik](verification/P6.3/example/conflict.md). |

Status luar `partial` dengan exit 2 menandai konflik potensial, input berubah atau kesegaran tidak diketahui. Ini tetap dapat terjadi pada indeks yang utuh. Gunakan JSON untuk hash penuh atau `--format markdown` untuk ringkasan. [Hasil pengujian](verification/P6.3/RESULTS.md).

### INDEX per versi dan serah terima · P6.4

`/read-codebase index` membuka versi aktif pada lane saat ini. `/read-codebase index --at S001` memilih satu versi tersimpan, termasuk inventory. Gunakan root proyek dan direktori data eksternal yang sama. Perintah ini hanya membaca. Tidak ada penerbitan snapshot, penulisan laporan atau parsing ulang AST. Versi tanpa ekspor juga bisa dibuka.

Untuk membuat salinan Markdown saat menerbitkan versi, gunakan `--save-reports` pada read, deep atau update. [INDEX.md](verification/P6.4/example/INDEX.md) maksimal 8.192 byte dan `report.json` tetap berisi hasil lengkap. Kombinasi `--save-reports --format markdown` juga menampilkan INDEX pada stdout. Tanpa ekspor, format Markdown read, deep dan update tetap menggunakan laporan biasa. Jangan menimpa laporan versi lama. Nama, jalur dan isi berkas hasil ekspor adalah data privat dan tidak boleh dijalankan.

#### Membuka ulang di agent lain

1. Bawa identitas proyek, lane, versi, `summary_key` bila tersedia, dan lokasi data lokal. Tanpa ID versi, periksa status dan history. Jangan memulai read untuk membuka versi yang sudah ada.
2. Jalankan `index --at S001` dengan ID yang diminta. Cocokkan identitas dan kunci dengan catatan lama. Gunakan [ringkasan yang dikembalikan](verification/P6.4/example/reopened.md) bila `reusable=true`. Buang catatan lama jika kuncinya berbeda. Ekspor yang dibagikan tidak menjadi sumber kebenaran. Perintah menyusun ulang ringkasan dari objek SQLite.
3. Tanyakan satu hal melalui `ask`, `flow` atau `impact` pada versi tersebut bila ada graph. Gunakan `diff` dengan parent untuk memeriksa perubahan. Kutip versi, jalur, baris dan hash bukti. Pada inventory hanya tersedia metadata file. Jangan menyimpulkan eksekusi program dari jalur statis.
4. Bila [ringkasan dibatalkan](verification/P6.4/example/invalidated.md), baca diagnosis dan `verify --at S001`. Untuk pertanyaan historis, pilih versi secara eksplisit dan sebutkan kesegaran sumber. Minta pembaruan hanya jika perlu. Jangan otomatis mengubah atau mengganti versi.

#### Batas pemakaian ulang

- `summary_key` adalah SHA-256 JSON kanonis dari daftar berurutan `index-1`, project, lane, manifest_hash, config_hash dan graph_hash. ID versi dan waktu publikasi tidak termasuk. Dua versi identik pada lane sama dapat memakai kunci yang sama. Kunci mengikat input ringkasan. Teks Markdown tidak ditandatangani.
- `index` memakai pemeriksaan hash dan referensi dari verify. Pemeriksaan kesegaran membaca inventaris aman dua kali pada jalur normal. Seluruh cakupan dilindungi, sehingga perubahan berkas tanpa relasi langsung juga membatalkan ringkasan. `dependents` menampilkan maksimal sepuluh kandidat modul yang masih sama tetapi bergantung langsung atau transitif pada sumber yang berubah atau hilang. Pencarian memakai graph lama. Daftar kosong tidak membuktikan ketiadaan dampak.
- Kesegaran stale atau unknown, konflik potensial, lane Git yang tidak teridentifikasi atau kunci versi aktif yang berbeda menghasilkan `partial`, exit 2, `reusable=false` dan `summary=null`. Perubahan pointer selama pemeriksaan menghasilkan BUSY. Indeks rusak menghasilkan error tanpa ringkasan. Ekspor historis tetap utuh.
- Ringkasan JSON kanonis dibatasi 6.144 byte, terpisah dari metadata permintaan dan Markdown. Pratinjau mencakup hingga lima rute, lima dependensi dan sepuluh deklarasi beserta lokasi bukti. `truncated` menandai sampel terpotong. Ringkasan tidak membuktikan cakupan runtime. Untuk penyelidikan pada snapshot tanpa membaca sumber saat ini, gunakan show, graph atau ask dengan versi eksplisit.

Lihat [pengujian dua instalasi](verification/P6.4/RESULTS.md) dan [prosedur dalam skill](../skills/read-codebase/SKILL.md).

### Batas impor graph eksternal · P2.4

[Evaluasi P2.4](verification/P2.4/RESULTS.md) hanya membandingkan fixture lokal. Tidak ada aksi import pada CLI. Ekspor `graph.json` dari dua alat memakai format berbeda meski keduanya memiliki nomor skema 1. Format pembanding menyimpan versi skema dan versi produsen di metadata graph. Format internal menyimpan `schema` di akar, `graph_hash` dan identitas proyek serta snapshot.

Artefak eksternal tetap terpisah. Jangan mengikatnya ke snapshot hanya karena nama, baris atau hash JSON cocok. Periksa hash masing-masing file sumber, versi produsen, arah, jenis relasi dan bukti yang relevan sebelum mempertimbangkan impor. ID eksternal hanya berlaku dalam konteks artefak asal. Pertahankan confidence asli sebagai metadata penerbit. Kandidat eksternal paling tinggi INFERRED, tanpa mengubah status fakta lokal. Relasi tanpa arah yang pasti atau pemetaan unik tetap UNKNOWN. Jangan menjalankan isi graph atau membuka path dari JSON.

### Penyimpanan dan pemulihan · P3.1

Setiap indeks lokal `<output>/<project>/index.sqlite` menerima satu penulis untuk semua lane. `read` dan `--baseline` memesan transaksi dengan `BEGIN IMMEDIATE` sebelum memindai sumber. Indeks baru menyimpan skema secara terpisah agar interupsi saat pemindaian pertama dapat menyisakan indeks kosong yang valid. Tidak ada folder staging atau lock buatan sendiri.

- Objek konfigurasi, daftar file dan graph memakai SHA-256 atas JSON kanonis. Objek yang identik dapat dipakai ulang. Setiap publikasi menyimpan metadata versi, parent pada lane yang sama, run berhasil dan pointer dalam transaksi yang sama. Header baru juga mengikat isi run lewat `run_hash` internal. Header v1 lama tetap terbaca tanpa penulisan ulang.
- Sebelum commit, cocokkan basis dengan pointer, referensi graph dengan bukti dan file, serta isi objek dengan hash. Pembaca dapat melihat versi lengkap sebelumnya selama staging. Konflik kunci dapat menghasilkan `BUSY` termasuk saat commit. Percobaan yang gagal dicatat terpisah setelah rollback bila memungkinkan. `RUN_NOT_SAVED` berarti catatan itu juga gagal. Proses yang mati mendadak bisa tidak meninggalkan catatan gagal.
- Bila jawaban hilang, cek `status` sebelum mengulang. Commit tetap berlaku walau respons atau ekspor gagal. `REPORT_NOT_SAVED` hanya menyangkut ekspor. `status` dan `graph` tidak menulis. Jika SQLite perlu membatalkan transaksi melalui jurnal, keduanya bisa melaporkan `RECOVERY_REQUIRED`. Jangan hapus jurnal secara manual.

Gunakan `--recover --root "<project-dir>" --output "<data-dir>"` sebagai operasi CLI tersendiri dengan JSON. SQLite boleh memulihkan jurnal pada indeks yang sudah ada. Pembukaan berikutnya untuk `read` juga dapat melakukan rollback otomatis lalu melanjutkan pemindaian. Gunakan `--recover` untuk memeriksa tanpa memindai sumber atau menambah run dan versi. Root tetap diperlukan untuk identitas dan metadata Git.

Hasil sukses memiliki `operation=recover` dan `data` berisi `project`, `lane`, `active` (boleh null), `checked_lanes` dan `checked_snapshots`. Pemeriksaan meliputi `quick_check`, seluruh header versi dan run sukses terkait, urutan parent per lane, kecocokan pointer terakhir serta objek dan referensi graph versi aktif tiap lane. Jumlah snapshot menghitung header, bukan audit isi setiap objek historis. `NO_BASELINE` berlaku bila indeks belum tersedia. `INDEX_CORRUPT` menghentikan operasi tanpa merekonstruksi pointer atau menimpa versi. Lihat [uji interupsi dan batasnya](verification/P3.1/RESULTS.md).

### Perubahan terhadap induk dan cache sintaks · P3.2

Setiap `read` dan `update` yang berhasil menyertakan `data.delta` dan `data.comparison_reason`. Lihat [contoh S001 ke S002](verification/P3.2/example/delta.json). Pembandingan menggunakan parent di lane yang sama. Pembacaan penuh tetap mengekstrak semua modul yang didukung.

| Bagian | Arti |
|---|---|
| `changes` | Hitungan P1.4 tetap kompatibel. Rename juga dihitung sebagai satu path hilang dan satu path baru |
| `delta.added`, `removed`, `modified` | Daftar path relatif terurut. Dua daftar pertama sudah mengeluarkan pasangan rename yang unik. Modifikasi memakai hash byte pada path yang sama |
| `delta.renamed` | Daftar objek `before` dan `after`. Satu file hilang dan satu file baru harus berisi byte identik yang hanya muncul sekali di seluruh inventaris masing-masing. Ini inferensi. Pindah sekaligus edit tetap terpisah |
| `delta.ambiguous` | Kelompok `removed` dan `added` dengan hash sama tetapi tidak unik. Path juga tetap ada di daftar hapus dan tambah. Jangan menjumlahkan kelompok ini lagi |
| `delta.affected` | Modul tidak berubah yang berpotensi terdampak, terurut tanpa duplikasi. Null pada inventory. Daftar kosong pada structural berarti tidak ada kandidat yang ditemukan |
| `comparison_reason` | Null jika sebanding. `NO_BASELINE` untuk versi pertama, `PROFILE_CHANGED` untuk profil tidak kompatibel dan `GLOBAL_CHANGE` untuk perubahan konfigurasi resolver TS. Jika tidak sebanding, `delta` dan `changes` bernilai null |

Relasi balik memakai graph sebelum dan sesudah. Mulai dari seluruh path yang berubah, kedua sisi rename dan modul dengan hasil binding, bukti relasi atau alasan unresolved yang berubah. Ikuti target akhir, modul perantara pada import dan re-export, serta calls ke arah pemakai. Abaikan deklarasi lokal dan kunjungi setiap path sekali. Dampak ini bersifat statis. File yang berubah langsung ada di daftar perubahan, tidak digandakan sebagai konsumen. Markdown menampilkan hingga sepuluh rename dan sepuluh kandidat. JSON menyimpan daftar lengkap.

#### Mesin internal untuk P3.3

Pada `baseline.create(..., requested="update")`, lintasan pertama tetap menginventarisasi dan menghitung hash. Cek profil efektif sebelum mengambil cache. Perbedaan parser, interpreter, resolver, kedalaman atau aturan cakupan memaksa ekstraksi penuh. Bila ada pengecualian berupa link, hardlink, file khusus, ukuran berlebih, byte nol atau encoding gagal, `scope.exclusions_hash` mengikat himpunan path dan alasan melalui hash. Perubahan pengecualian semacam ini menahan perbandingan secara konservatif.

Pada structural, tabel lokal `syntax_cache` menyimpan fakta sintaks per lane dan path sebelum resolusi. Data ini mencakup nama simbol dan binding, bukti, kandidat panggilan dan nama yang menutupi binding lain. Perlakukan sebagai data privat. Cache tidak menyimpan teks sumber atau objek parser. Header baru dapat memuat `syntax_hash` internal yang mengikat versi cache dan checksum per path. Hanya cache aktif tiap lane dipertahankan. Tabel diperbarui dalam transaksi publikasi yang sama. Snapshot lama tetap memakai objek graph masing-masing. Cache yang hilang, berasal dari versi lama atau gagal checksum memicu `full` dengan `CACHE_INVALID`. Integritas objek riwayat tetap wajib. Jika parent rusak, hentikan dengan `INDEX_CORRUPT`.

Lintasan verifikasi mengambil sintaks hanya jika path dan hash byte cocok. File baru, berpindah atau berubah diekstrak lagi. Semua binding, panggilan dan siklus diselesaikan ulang, termasuk terhadap modul yang baru ditambahkan. Ini menjaga bukti dan menghindari target usang. `run.actual` pada mesin internal bernilai `incremental` untuk inventaris berbeda yang kompatibel, `reuse` untuk inventaris sama dengan cache valid, atau `full` disertai `run.reason` saat fallback. `analysis.parsed` mencakup hasil sintaks valid, `run.metrics.parsed` menghitung ekstraksi sintaks baru dan `reused` menghitung modul dari cache. Untuk inventory, hitungan tersebut merujuk pada entri inventaris baru atau berubah dan entri yang identik. Kedua lintasan tetap membaca byte. Tidak ada jaminan bahwa waktu total berkurang sebanding dengan jumlah modul yang tidak diparse ulang.

### Perintah versi · P3.3

Semua contoh menggunakan helper, root dan lokasi data eksternal yang sama. Contoh pertama menyimpan baseline struktural bila lane belum punya versi. Ketiga kueri terakhir hanya membuka indeks yang sudah ada. [Contoh keluaran diff](verification/P3.3/example/diff.md) berasal dari fixture terpisah.

```powershell
python -I -B $cli --root $target --output $data --request '/read-codebase update' --profile structural
python -I -B $cli --root $target --output $data --request '/read-codebase update'
python -I -B $cli --root $target --output $data --request '/read-codebase history'
python -I -B $cli --root $target --output $data --request '/read-codebase show S001'
python -I -B $cli --root $target --output $data --request '/read-codebase diff S001 S002' --format markdown
```

- `update` tanpa profil mewarisi kedalaman aktif pada lane saat ini setelah mengunci penulis. Tanpa parent, default inventory dan `actual=full` dengan `reason=NO_BASELINE`. Gunakan `--profile structural` atau `--profile inventory` untuk pilihan eksplisit. `read` tetap menghitung ulang dengan default inventory. Gunakan `read --profile structural` dengan flag terpisah dari string permintaan untuk memaksa ekstraksi ulang graph. Update identik dengan cache valid tetap membuat ID berikutnya dan memakai objek berhash sama.
- `data.architecture` memisahkan jumlah perubahan simpul dan relasi dari hitungan file, beserta jumlah perubahan bukti saja. Nilainya null bila struktur tidak bisa dibandingkan. Ringkasan baru turut disimpan pada `run.comparison` dalam transaksi publikasi.
- `history` menampilkan semua lane menurut urutan numerik snapshot, hanya versi terbit. `active` menunjuk lane sekarang. Daftar boleh kosong. Periksa checksum header, run, urutan parent dan pointer. History tidak memuat semua objek graph. Versi lama tanpa ringkasan memakai perbandingan hash untuk label baseline, changed, unchanged atau profile_changed. Rincian yang belum tersimpan tetap null.
- `show` mengembalikan `manifest` serta `graph` terverifikasi pada ID yang dipilih, termasuk bukti historis walau file sudah dihapus. `lane` di akar data adalah lane sekarang dan `manifest.lane` adalah lane versi terpilih. Gunakan profil pada manifest untuk mengenali graph kosong inventory. Tidak tersedia teks sumber historis.
- `diff` memuat kedua ID pada transaksi baca yang sama. Urutan ID menentukan arah. Tidak ada pembacaan ulang sumber, penggunaan cache aktif atau perpindahan pointer. `SNAPSHOT_NOT_FOUND` berlaku juga saat ID eksplisit diminta pada indeks kosong. Lihat bagian 6.

### Gangguan saat publikasi · P3.5

Penulis memeriksa kembali identitas Git yang didukung saat memvalidasi penyimpanan, termasuk setelah menyiapkan pointer dan sebelum commit. Jika lane atau HEAD yang teramati berubah pada tahap ini, batalkan transaksi dengan `INPUT_UNSTABLE`. Jangan pindahkan hasil ke branch baru atau mencoba menerbitkannya di sana. Perubahan antarpendataan tetap mendapat satu kesempatan pengulangan dari awal. Ini pemeriksaan pada beberapa titik waktu. Proses lain masih dapat mengubah filesystem di luar titik pemeriksaan.

| Hasil | Arti dan respons |
|---|---|
| `STORAGE_FULL` | SQLite mencapai batas ruang database atau sistem melaporkan ruang habis. Periksa kapasitas lokasi data dan status sebelum mengulang. Pertahankan indeks dan jurnal |
| `RUN_NOT_SAVED` | Diagnosis tambahan bila catatan percobaan gagal tidak dapat disimpan. Status bisa menunjukkan percobaan sebelumnya |
| `INPUT_UNSTABLE` | Input terus berubah saat verifikasi atau identitas Git berubah saat publikasi. Periksa branch dan tunggu perubahan selesai sebelum mencoba lagi |
| `INCOMPLETE_INVENTORY` | Akses ke sebagian input gagal. Status partial tanpa versi baru. Jangan menyimpulkan file sudah dihapus |
| `CACHE_INVALID` | Alasan pembacaan penuh saat cache sintaks tidak dapat dipakai. Jika pembacaan pengganti gagal, versi dan cache sebelumnya tetap dipertahankan. Objek riwayat yang rusak tetap menghasilkan `INDEX_CORRUPT` |

Run yang gagal sebelum commit tidak membawa `run.comparison` untuk calon versi yang dibatalkan. Catatan kegagalan disimpan terpisah bila memungkinkan. Ekspor laporan setelah commit tetap mengikuti `REPORT_NOT_SAVED`. [Uji P3.5](verification/P3.5/RESULTS.md) membedakan kedua tahap dan mendokumentasikan cakupan simulasi ruang habis.

## 2. Identitas dan transisi

| Identitas | Aturan |
|---|---|
| `project` | ID lokal stabil yang terikat ke root nyata. Nama direktori, hash isi dan remote Git bukan identitas unik. Pindah lokasi perlu pemetaan eksplisit |
| `lane` | Jalur kerja dalam proyek. Tanpa Git gunakan `local`. Dengan Git bedakan worktree dan branch atau detached HEAD. Perpindahan kembali mengambil baseline jalur itu |
| `run` | ID unik per upaya pemindaian dalam proyek, termasuk gagal dan quick. Gunakan waktu mulai UTC dan durasi terpisah |
| `snapshot` | ID monoton dalam proyek, lintas lane, hanya untuk publikasi sukses. Jangan menggunakan kembali ID versi terbit. Nomor bisa berjarak |
| `base` dan `parent` | Base adalah pointer aktif saat run dimulai. Parent versi baru sama dengan base. Gunakan null pada baseline pertama di suatu lane. Induk wajib lebih lama, ada di proyek dan lane yang sama |
| `manifest_hash` | Sidik jari daftar file dalam cakupan, independen dari ID, waktu dan metadata Git |
| `graph_hash` | Sidik jari struktur beserta bukti relatif. Tidak memuat snapshot, waktu, narasi AI atau metrik run |
| `config_hash` | Sidik jari profil analisis efektif. Perubahan profil memerlukan pemeriksaan kompatibilitas walau byte sumber sama |

| Operasi dan keadaan | `actual` | Hasil |
|---|---|---|
| read pertama atau ulang | full | Hitung ulang seluruh struktur, buat versi baru meski identik |
| deep | full | Seperti read dengan profil kedalaman deep |
| update tanpa baseline | full | Versi awal dengan alasan `NO_BASELINE` |
| update identik dan cache valid | reuse | Versi baru memakai objek lama, nol parsing ulang |
| update dengan dampak terbatas | incremental | Analisis input berubah dan dependensi yang terdampak |
| update dengan cache tidak valid atau perubahan global | full | Sebutkan `CACHE_INVALID`, `PROFILE_CHANGED` atau `GLOBAL_CHANGE`. Bila rantai induk tidak dapat dipercaya, hentikan dengan `INDEX_CORRUPT` |
| quick | preview | Ringkasan berlabel terbatas tanpa versi baru |
| Kueri, termasuk verify dan index | Tidak membuat run scan | Tidak menggeser pointer. Verify hanya melaporkan temuan |

**Publikasi.** Hanya run pemindaian berstatus `ok` selain quick boleh menerbitkan snapshot. Simpan objek dan manifest terverifikasi sebelum mengalihkan pointer secara atomik. Kunci penulis per proyek dan periksa ulang base sebelum commit. Jika penulis lain aktif, laporkan `BUSY`. Jika input berubah, ulangi pemeriksaan sekali. Bila tetap berubah, laporkan `INPUT_UNSTABLE`. Setelah crash sebelum commit, versi lama tetap aktif dan bisa dibaca setelah rollback bila diperlukan.

**Hasil terbatas.** `partial` berarti ada temuan yang boleh ditampilkan namun input wajib tidak lengkap, misalnya parse error atau akses sebagian ditolak. Jangan menerbitkan snapshot atau menampilkan penghapusan dari ruang yang gagal dibaca. `error` berarti tidak ada hasil yang dapat diandalkan, misalnya root tidak terbaca atau penyimpanan gagal. Keduanya mempertahankan pointer dan memberi alasan. File di luar profil dukungan dilaporkan sebagai dilewati. Relasi dinamis yang tidak terpecahkan tetap dicatat sebagai unresolved dan tidak otomatis menggagalkan scan.

## 3. Keluaran

Satu permintaan menghasilkan objek dengan `schema`, `operation`, `status`, `data` dan `diagnostics`. Status adalah `ok`, `partial` atau `error`. Diagnostics berisi daftar objek dengan kode stabil `code` dan teks aman `message`. Status selain ok membutuhkan sekurangnya satu diagnosis. Gunakan `operation: null` bila aksi tidak dikenali. Untuk pemindaian yang sudah dimulai, data memuat `run` beserta ringkasan cakupan bila tersedia, termasuk saat gagal. Error sebelum run atau kueri gagal mengembalikan data null. Jika host memakai exit code, gunakan 0 untuk ok, 2 untuk partial dan 1 untuk error.

**Contoh respons** berikut adalah tiga pesan independen yang ditaruh dalam satu daftar untuk dibaca bersama.

```json
[
  {"schema":1,"operation":"status","status":"ok","data":{"project":"P-demo","lane":"local","active":"S003","health":"ok","freshness":"unchecked","last_run":"R3","last_ms":12,"scope":"all-py"},"diagnostics":[]},
  {"schema":1,"operation":"show","status":"error","data":null,"diagnostics":[{"code":"SNAPSHOT_NOT_FOUND","message":"S099 tidak ditemukan di proyek ini."}]},
  {"schema":1,"operation":"diff","status":"error","data":null,"diagnostics":[{"code":"INVALID_ARGUMENT","message":"Berikan dua ID snapshot."}]}
]
```

| Operasi | Isi minimum `data` saat berhasil |
|---|---|
| read, update, deep, quick | `run`, `coverage`, ringkasan perubahan atau penanda baseline/preview |
| history | `project`, `active` pada lane sekarang dan `versions` dari semua lane berurutan menurut ID numerik. Tiap baris berisi snapshot, parent, lane, UTC, mode, cakupan dan ringkasan |
| status | Bentuk contoh di atas. Saat kosong, active dan detail run null. Pisahkan kesehatan indeks dari freshness `unchecked`, `current`, `stale` atau `unknown` |
| show | Manifest terpilih dan referensi graph historis sesuai hash |
| diff | Objek perbandingan di bagian 6 |
| graph dan laporan lapisan | Snapshot, cakupan, simpul dan relasi terpilih, unresolved, batas tampilan |
| flow, impact, ask | Snapshot, ringkasan, bukti dan celah. Flow memuat urutan serta cabang. Impact memisahkan dampak langsung, transitif dan kandidat tes |
| verify | Snapshot, pemeriksaan hash, referensi rusak, status kesegaran dan sumber historis yang tidak tersedia. Integritas rusak menghasilkan diagnosis eksplisit |
| index | Identitas versi, hash, kesegaran, status pemakaian ulang dan ringkasan terbatas. Ringkasan bernilai null bila pemakaian ulang dibatalkan |

### Run

Contoh kecil M berada di proyek tersendiri, terpisah dari urutan A/B/C di [fixtures.md](fixtures.md). Baris R1–R5 berurutan. Setiap baris adalah nilai `data.run`. `active` adalah pointer setelah operasi, `snapshot` adalah versi yang diterbitkan run ini. Status run harus sama dengan status respons. `reason` wajib saat fallback, partial atau error. `metrics.ms` dan `metrics.parsed` adalah bilangan bulat nonnegatif, tanpa waktu publikasi di dalam hash.

```json
[
  {"schema":1,"project":"P-demo","lane":"local","run":"R1","utc":"2026-01-01T00:01:00Z","tool":"demo-1","requested":"read","actual":"full","status":"ok","base":null,"snapshot":"S001","active":"S001","reason":null,"metrics":{"ms":12,"parsed":1}},
  {"schema":1,"project":"P-demo","lane":"local","run":"R2","utc":"2026-01-01T00:02:00Z","tool":"demo-1","requested":"update","actual":"reuse","status":"ok","base":"S001","snapshot":"S002","active":"S002","reason":null,"metrics":{"ms":12,"parsed":0}},
  {"schema":1,"project":"P-demo","lane":"local","run":"R3","utc":"2026-01-01T00:03:00Z","tool":"demo-1","requested":"read","actual":"full","status":"ok","base":"S002","snapshot":"S003","active":"S003","reason":null,"metrics":{"ms":12,"parsed":1}},
  {"schema":1,"project":"P-demo","lane":"local","run":"R4","utc":"2026-01-01T00:04:00Z","tool":"demo-1","requested":"update","actual":"incremental","status":"partial","base":"S003","snapshot":null,"active":"S003","reason":"PARSE_ERROR","metrics":{"ms":12,"parsed":0}},
  {"schema":1,"project":"P-demo","lane":"local","run":"R5","utc":"2026-01-01T00:05:00Z","tool":"demo-1","requested":"read","actual":"full","status":"error","base":"S003","snapshot":null,"active":"S003","reason":"ACCESS_DENIED","metrics":{"ms":12,"parsed":0}}
]
```

Pada R4 file berubah dan inventaris berhasil tetapi sintaksnya gagal diparse. Pada R5 akses root ditolak setelah run terdaftar. Metrik parsed menghitung file yang berhasil diparse ulang. Setelah R4 dan R5, history tetap berisi S001–S003. Upaya gagal dapat dilihat melalui catatan run.

Untuk update pertama pada proyek baru, gunakan bentuk R1 dengan `requested="update"`, `actual="full"` dan `reason="NO_BASELINE"`. Untuk quick gunakan `requested="quick"`, `actual="preview"`, `snapshot=null` dan `active=base`.

## 4. Manifest dan hash

Sumber M hanya berisi `api.py` berikut dalam UTF-8 tanpa BOM, LF dan satu newline akhir.

```python
def load():
    return []

def tickets():
    return load()
```

Hitung SHA-256 byte mentah untuk file. Untuk `files`, `graph` dan `profile` gunakan SHA-256 atas JSON UTF-8 tanpa BOM atau newline, kunci objek diurutkan menurut kode Unicode, tanpa spasi pemisah dan tanpa escape ASCII tambahan untuk Unicode. Gunakan string, integer, boolean, null, array dan objek dengan kunci unik. Hindari float. Digest terdiri dari 64 digit heksadesimal kecil. Hash memeriksa kesamaan isi dan integritas, tidak membuktikan keaslian penerbit.

- Path relatif menggunakan `/`. Tolak path absolut, drive, komponen kosong, `.`, `..`, backslash dan pelarian via link. Deteksi tabrakan setelah normalisasi. File diurutkan menurut path. Jangan memasukkan path rahasia yang dikecualikan ke manifest.
- `coverage.found` menghitung file yang teramati, tanpa menebak isi direktori yang dipangkas. `found = eligible + jumlah skipped` dan `eligible = parsed + failed` untuk inventaris final. `skipped` berisi jumlah per alasan, misalnya unsupported atau ignored. Bila enumerasi terputus, beri label cakupan tidak lengkap dan jangan menerbitkan versi. Dalam mode reuse, parsed pada coverage menghitung hasil valid termasuk cache, sedangkan metrics.parsed hanya pekerjaan baru.
- `files` berisi satu entri per input eligible. Untuk versi terbit semua berstatus parsed, termasuk hasil inventaris profil awal. Status failed dan reason hanya di laporan upaya. Bila Git tersedia, `git` berisi branch atau null, HEAD atau null dan kondisi dirty jika diketahui. Hash tetap meliputi perubahan lokal.
- Profil memuat versi parser dan resolver, cakupan efektif termasuk aturan ignore dan kedalaman. Nilai ringkas pada M mewakili profil tetap fixture. Implementasi perlu menyertakan seluruh parameter yang mengubah fakta.

```json
{
  "schema": 1,
  "project": "P-demo",
  "lane": "local",
  "snapshot": "S001",
  "parent": null,
  "run": "R1",
  "git": null,
  "profile": {"parser":"demo-1","scope":"all-py","resolver":"local-1","depth":"standard"},
  "config_hash": "2df346637c1858f14ed2091373344c6ae5c2d4b3fcfc1032b9d1a42f2d99bf12",
  "files": [
    {"path":"api.py","hash":"097980db6812d0bcf7edf011361a5708ed98609f2961dbbc2aa25bf712a55912","language":"python","state":"parsed","reason":null}
  ],
  "manifest_hash": "fdd13c224e8eb4fad6a8a2162222d77aae2ff2ddb32523417d01f7d6e39dfec1",
  "graph_hash": "6daab07fa9519c55d0f7fc4978756a936db6785995ba6c6bdff7b2338456364e",
  "coverage": {"found":1,"eligible":1,"parsed":1,"failed":0,"skipped":{}}
}
```

Manifest S002 menggunakan objek di atas dengan `snapshot=S002`, `run=R2` dan `parent=S001`. S003 menggunakan `snapshot=S003`, `run=R3` dan `parent=S002`. Ketiga hash tetap sama.

## 5. Graph dan bukti

```json
{
  "nodes": [
    {"id":"api.load","kind":"function","module":"api","name":"api.load","evidence":["E1"]},
    {"id":"api.tickets","kind":"function","module":"api","name":"api.tickets","evidence":["E2"]}
  ],
  "edges": [
    {"source":"api.tickets","kind":"calls","target":"api.load","status":"EXTRACTED","method":"local_symbol","evidence":["E3"]}
  ],
  "evidence": [
    {"id":"E1","path":"api.py","hash":"097980db6812d0bcf7edf011361a5708ed98609f2961dbbc2aa25bf712a55912","symbol":"api.load","lines":[1,2]},
    {"id":"E2","path":"api.py","hash":"097980db6812d0bcf7edf011361a5708ed98609f2961dbbc2aa25bf712a55912","symbol":"api.tickets","lines":[4,5]},
    {"id":"E3","path":"api.py","hash":"097980db6812d0bcf7edf011361a5708ed98609f2961dbbc2aa25bf712a55912","symbol":"api.tickets","lines":[5,5]}
  ],
  "unresolved": []
}
```

- Node memiliki ID unik, jenis, modul, nama terkualifikasi dan minimal satu bukti deklarasi. Format ID internal bebas bila stabil dalam proyek dan membedakan layanan, modul dan simbol. Untuk endpoint gunakan identitas layanan, metode dan pola path. Perubahan baris saja tidak boleh mengubah ID.
- Identitas edge adalah tuple terarah `(source,kind,target)`. Kedua simpul harus ada. Gabungkan bukti untuk tuple yang sama. Jenis awal meliputi `imports`, `calls`, `renders`, `requests`, `handles`, `guards`, `reads`, `writes`, `publishes`, `consumes` dan `tested_by`. Import saja tidak cukup untuk calls.
- Bukti statis memakai ID lokal graph, path dan hash yang cocok dengan manifest, simbol serta baris 1-based inklusif dalam batas file. Snapshot yang mengikat graph memberi identitas lengkap `(project,snapshot,evidence.id)`. Saat mengekspor bukti mandiri sertakan identitas lengkap. Jangan menampilkan isi file terbaru sebagai bukti lama jika hash berbeda.
- `EXTRACTED` perlu bukti eksplisit. `INFERRED` memerlukan alasan dan bukti pendukung. `RUNTIME_VERIFIED` memerlukan referensi hasil tes, sidik jari input, lingkungan dan skenario yang cocok. `CONFLICT` menyimpan kedua sumber yang berlawanan. `UNKNOWN` masuk `unresolved` dengan sumber, jenis, alasan dan bukti, tanpa target fiktif. Jangan menjalankan proyek target untuk memperoleh bukti runtime.
- Urutkan node dan bukti menurut ID, edge menurut tuple identitas, daftar ID bukti secara leksikografis dan unresolved menurut representasi JSON kanonik. Gunakan urutan yang sama saat full read dan update. Pisahkan penjelasan model dari graph yang di-hash.

## 6. Diff dan kompatibilitas

**Cakupan CLI P3.3.** `full` berarti kedua profil sebanding untuk dimensi yang tersedia. Inventory membandingkan file, sedangkan structural juga membandingkan simpul berdasarkan ID dan relasi berdasarkan source, kind dan target. `architecture` merangkum jumlah per jenis perubahan. Fakta dengan identitas dan atribut sama yang hanya berganti ID bukti masuk `evidence_changes`. Gunakan `show` pada sisi masing-masing untuk membuka rincian bukti. Kontrak aplikasi dan alur runtime belum diekstrak. `contracts` dan `flows` tetap null dengan penjelasan di `limits`. Contoh M di bawah menggambarkan format target jika semua dimensi sudah diperiksa.

Untuk dampak, telusuri balik dependensi dari file yang berubah pada masing-masing graph. Ambil jalur terpendek per konsumen yang tidak berubah, utamakan versi tujuan ketika jarak sama. `path` berurutan dari konsumen ke dependensi, `distance` menghitung lompatan antarmodul, `snapshot` mengikat ID `evidence` dan `status=INFERRED`. Setiap jalur memakai satu versi saja. Tampilkan maksimal 100 kandidat terdekat dengan batas eksplisit bila terpotong. Markdown menampilkan sampai 30 item per daftar. Relasi unresolved tanpa jalur terverifikasi tidak menjadi bukti dampak.

Jika profil berbeda, kembalikan `partial` dengan `LIMITED_COMPARISON` dan alasan khusus. Bila hanya parser, kedalaman atau resolver berganti, file masih bisa dibandingkan dalam cakupan yang sama. Bila cakupan berubah, hanya bandingkan modifikasi pada path bersama. Jika tidak ada irisan, kembalikan `INCOMPATIBLE_SNAPSHOT`. Jangan melaporkan perubahan struktur atau dampak dari profil yang berbeda.

Contoh diff tanpa perubahan untuk M. Semua daftar berikut wajib ada pada perbandingan penuh.

```json
{
  "schema": 1,
  "project": "P-demo",
  "from": "S001",
  "to": "S002",
  "compatibility": "full",
  "reasons": [],
  "files": [],
  "structure": [],
  "contracts": [],
  "flows": [],
  "evidence_changes": [],
  "impact": [],
  "limits": []
}
```

Bandingkan keadaan `from` terhadap `to` dalam proyek yang sama. Setiap item perubahan memuat `kind` (added, removed, modified atau renamed), `key` stabil, `before` dan `after`. Sisi yang tidak ada bernilai null. Untuk fakta graph, sertakan ID bukti relatif terhadap snapshot pada sisi masing-masing. Contoh item perubahan kontrak fiktif pada cabang uji terpisah dengan endpoint lama tetap ada.

```json
{"kind":"modified","key":"tickets GET /tickets response","before":{"field":"items","evidence":["E10"]},"after":{"field":"results","evidence":["E11"]}}
```

- `files` membandingkan path dan hash. Rename memerlukan kecocokan unik atau bukti tambahan. Jika ambigu tampilkan tambah dan hapus dengan batasan. `structure` membandingkan simpul dan edge. Perubahan lokasi baris saja masuk `evidence_changes`, tanpa tambah/hapus simpul.
- `contracts` membandingkan antarmuka yang dapat diamati. `flows` membandingkan langkah dan percabangan terbukti. `impact` berisi kandidat dampak dengan jarak, jalur bukti dan status, terpisah dari perubahan aktual. `limits` menjelaskan informasi yang tidak tersedia. Daftar kosong berarti diperiksa dan tidak ditemukan perbedaan. Gunakan null untuk dimensi yang tak dapat dibandingkan.
- `full` memerlukan kedua versi valid, skema terbaca dan profil setara. `limited` membutuhkan alasan eksplisit, misalnya `SCOPE_CHANGED` atau `PARSER_CHANGED`. Bandingkan hanya irisan yang diketahui setara dan jelaskan pengecualian. Tandai dimensi yang tidak bisa dinilai dengan null dan respons partial. Jika tidak ada dasar bersama, kembalikan error `INCOMPATIBLE_SNAPSHOT`. Jangan mengubah versi lama.
- Tolak proyek berbeda dengan `PROJECT_MISMATCH`. Tolak versi skema tidak didukung dengan `UNSUPPORTED_SCHEMA`, tanpa menebak format. Perubahan wajib yang memutus kompatibilitas memerlukan nomor skema baru. Metadata tambahan opsional boleh diabaikan pembaca lama setelah integritas objek asli diperiksa.
- Bandingkan dua ujung secara langsung. Riwayat setiap langkah tetap tersedia lewat history. Perubahan yang muncul lalu dibatalkan tidak boleh dilaporkan sebagai perubahan bersih.

### Contoh dua versi dengan perubahan nyata

Gunakan proyek sintetis terpisah `P-response` dengan lane local. S001 dan S002 sukses, S002 berinduk S001, skema dan profil sama. Hanya byte `service/routes.py` berubah. Endpoint serta identitas handler tetap. Bukti E10 pada S001 dan E11 pada S002 menunjukkan perubahan nama field dari contoh di atas. Bukti E12 pada S002 menunjukkan `Board` tetap membaca `items`. Ketiga ID ini hanya berlaku dalam proyek contoh ini. Tidak ada hasil eksekusi.

| Bagian diff | S001 → S002 | S002 → S001 |
|---|---|---|
| compatibility | full | full |
| files | Satu modified pada routes.py dengan hash lama dan baru | Satu modified dengan urutan hash terbalik |
| structure | Tidak ada simpul atau relasi ditambah atau dihapus | Sama |
| contracts | Respons GET /tickets berubah dari items ke results | Respons berubah dari results ke items |
| evidence_changes | E10 digantikan E11 pada handler | E11 digantikan E10 |
| impact | Board berisiko kehilangan daftar karena E12 masih membaca items | Field kembali cocok dengan pembacaan UI. Uji ulang render |
| limits | Kegagalan UI belum diamati | Pemulihan UI belum diuji |

Urutan alur tetap. Perubahan nama field tercatat pada contracts. Membalik arah berarti menilai ulang dampak pada tujuan yang baru. Kedua kueri meninggalkan S002 aktif.

## 7. Payload negatif

Setiap baris mendefinisikan satu payload invalid secara utuh lewat satu penggantian field pada contoh M. Gunakan salinan baru R1, manifest S001, node pertama, edge pertama, bukti pertama atau diff di atas. Timpa `field` dengan `value`. Uji aturan objek sebelum checksum luar agar penyebab teridentifikasi. `expect` adalah diagnosis yang diharapkan. Jangan mengubah fixture asli.

```json
[
  {"object":"run","field":"snapshot","value":null,"expect":"RUN_PUBLICATION"},
  {"object":"manifest","field":"parent","value":"S001","expect":"PARENT_CYCLE"},
  {"object":"manifest","field":"manifest_hash","value":"0000000000000000000000000000000000000000000000000000000000000000","expect":"HASH_MISMATCH"},
  {"object":"node","field":"evidence","value":["E99"],"expect":"MISSING_EVIDENCE"},
  {"object":"edge","field":"target","value":"api.absent","expect":"DANGLING_EDGE"},
  {"object":"edge","field":"status","value":"RUNTIME_VERIFIED","expect":"RUNTIME_PROOF_REQUIRED"},
  {"object":"evidence","field":"lines","value":[5,4],"expect":"BAD_RANGE"},
  {"object":"evidence","field":"path","value":"../api.py","expect":"UNSAFE_PATH"},
  {"object":"diff","field":"to","value":"S099","expect":"SNAPSHOT_NOT_FOUND"},
  {"object":"diff","field":"compatibility","value":"limited","expect":"REASON_REQUIRED"}
]
```

Semua payload invalid harus ditolak tanpa mengubah pointer, isi graph atau versi apa pun. Pengujian contoh dan keterbatasannya dicatat di [hasil P0.2](verification/P0.2/RESULTS.md).
