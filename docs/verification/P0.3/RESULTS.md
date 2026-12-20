# P0.3 · Bukti pemilihan teknologi

18 Desember 2026 · [Keputusan dan sumber](../../technology-selection.md) · [Roadmap](../../../ROADMAP.md) · [Handoff](../../../HANDOFF.md)

**Hasil** · Uji kandidat lokal lulus setelah satu asumsi tentang grammar dikoreksi. Semua input sintetis dibuat oleh [probe.py](probe.py) di direktori sementara di bawah root pengembangan. [probe.cjs](probe.cjs) menjadi pembanding compiler TypeScript. Tidak ada akses ke proyek contoh privat.

## Lingkungan dan sumber keputusan

- Windows AMD64, Python 3.12.10, SQLite 3.49.1, Node v24.15.0, TypeScript 5.9.3, tree-sitter 0.27.0, tree-sitter-typescript 0.23.2 dan tree-sitter-python 0.25.0. Versi dipilih untuk eksperimen yang dapat diulang.
- Context7 CLI berhasil mengambil dokumentasi `/tree-sitter/py-tree-sitter/v0.27.0` tentang parsing bytes serta atribut node. Lihat [referensi binding](https://github.com/tree-sitter/py-tree-sitter/blob/v0.27.0/README.md) dan [atribut Node](https://github.com/tree-sitter/py-tree-sitter/blob/v0.27.0/docs/classes/tree_sitter.Node.rst). Cache npm bawaan sempat ditolak dengan EPERM. Percobaan melalui cache terpisah berhasil. Tidak ada instalasi global.
- Variabel `OPENROUTER_API_KEY` tidak tersedia pada lingkup proses, pengguna atau mesin. Tidak ditemukan tool Jev/OpenRouter terhubung. Tidak ada panggilan, probabilitas, atau keputusan Jev. Tidak ada model pengganti. Rekomendasi pada dokumen teknologi adalah penilaian Codex.
- Hipotesis untuk peninjauan Jev bila akses tersedia adalah pilihan bertipe antara satu runtime Python dengan parser native atau dua runtime dengan TypeScript Compiler API untuk kebutuhan ekstraksi sintaks. Pertanyaan kedua membandingkan jumlah mekanisme pemulihan antara transaksi satu basis data dan indeks dengan objek eksternal. Gunakan hanya bukti sintetis anonim. Hasil penilaian tidak menggantikan uji lokal.

## Reproduksi dari root pengembangan

Gunakan direktori eksperimen `.p03-probe` baru dan kosong. Folder ini khusus uji, tidak disertakan dalam paket. Perintah persiapan di bawah menyematkan versi hasil resolusi awal. Pada sesi asli pip download memilih versi tanpa pin dan instalasi lokal memakai pin. Pengambilan wheel dan pengisian cache npm pertama membutuhkan jaringan. Tidak ada kewajiban memasang Node untuk core produk yang direncanakan.

```powershell
python -B -m pip --disable-pip-version-check download --only-binary=:all: --no-deps --no-cache-dir -d .p03-probe/wheels tree-sitter==0.27.0 tree-sitter-typescript==0.23.2 tree-sitter-python==0.25.0
$env:npm_config_cache="$PWD\.p03-probe\npm-cache"
npm install --ignore-scripts --prefix .p03-probe/ts --no-fund --no-audit typescript@5.9.3
```

Langkah berikut memakai wheel lokal dan cache npm yang sudah terisi. Jika dijalankan di sesi PowerShell baru, set kembali `npm_config_cache` seperti di atas.

```powershell
python -B -m pip --disable-pip-version-check install --no-index --find-links .p03-probe/wheels --target .p03-probe/lib --no-deps --no-compile tree-sitter==0.27.0 tree-sitter-typescript==0.23.2 tree-sitter-python==0.25.0
npm install --offline --ignore-scripts --prefix .p03-probe/ts-offline --no-fund --no-audit typescript@5.9.3
node -e "const ts=require('./.p03-probe/ts-offline/node_modules/typescript'); console.log(ts.version,ts.createSourceFile('Board.tsx','const view=<p/>',ts.ScriptTarget.Latest,true,ts.ScriptKind.TSX).statements.length)"
python -B -I -u docs/verification/P0.3/probe.py
python -B docs/verification/P0.2/check_examples.py
```

Probe Python menggunakan `ts/node_modules` untuk eksperimen utama. Perintah Node terpisah memeriksa instalasi ulang di `ts-offline`. Hasilnya `5.9.3 1`. Jangan menyamakan mode offline package manager dengan pengujian mesin yang diblokir total dari jaringan.

### Identitas artefak yang diamati

Checksum berikut adalah rekaman lokal, belum merupakan daftar hash distribusi lintas platform.

| Artefak | SHA-256 |
|---|---|
| tree_sitter-0.27.0-cp312-cp312-win_amd64.whl | `b595666aae161f21307b5c6475aff305f073fee7413cb51bf2e0a06b2e686d71` |
| tree_sitter_typescript-0.23.2-cp39-abi3-win_amd64.whl | `3f730b66396bc3e11811e4465c41ee45d9e9edd6de355a58bbbc49fa770da8f9` |
| tree_sitter_python-0.25.0-cp310-abi3-win_amd64.whl | `9bcde33f18792de54ee579b00e1b4fe186b7926825444766f849bf7181793a76` |

Integritas TypeScript 5.9.3 dari lockfile npm eksperimen adalah `sha512-jl1vZzPDinLr9eUt3J/t7V6FgNEw9QjvBPdysz9KfQDD41fQrC2Y4vKQdiaUpFT4bXlb1RHhLpp8wtm6M5TgSw==`.

## Hasil yang diamati

```text
PASS ast: import, call and syntax error
OBS Tree-sitter TSX accepts generic arrow <T>
PASS Tree-sitter: PY/TS/TSX valid, invalid, byte span, TS vs TSX
OBS TypeScript TSX generic arrow diagnostics 17008,1382,1005
PASS Node v24.15.0 TypeScript 5.9.3 TS/TSX valid and invalid
PASS JSON: two standalone documents, two graph copies
PASS SQLite: 2 versions, 1 object, isolated reader, busy writer, rollback, reopen
PASS unchanged inputs, no Git, space and Unicode (1.336s)
```

Exit code 0. Durasi internal mencakup uji gabungan setelah impor, tidak mengukur throughput parser. Regresi P0.2 juga lulus untuk delapan blok JSON, empat hash, lima run dan sepuluh kasus negatif.

| Harapan | Observasi dan batas |
|---|---|
| Python dan TS/TSX dapat dibaca tanpa mengimpor kode target | AST dan Tree-sitter menemukan bentuk sintaks yang diuji. Compiler membaca TS dan TSX langsung. Belum memeriksa resolusi import atau tipe |
| Kedua parser TSX menolak contoh generik yang ambigu | Asumsi awal gagal dengan AssertionError. Pengujian terpisah menunjukkan Tree-sitter menerima fungsi generik di TS dan TSX, sedangkan compiler menolak saat diberi nama TSX. Uji baru mempertahankan perbedaan dan menambahkan kontrol type assertion serta JSX |
| Dua snapshot identik memakai satu objek | SQLite menyimpan dua versi dan satu payload. Dua JSON mandiri memuat dua salinan. Dedup berasal dari desain objek, bukan fitur otomatis SQLite |
| Perubahan belum commit tidak terlihat dan rollback mempertahankan baseline | Koneksi kedua membaca S002, menerima SQLITE_BUSY saat mencoba menulis. Setelah exception buatan, pembukaan ulang hanya memperlihatkan S001 dan S002 |
| Tidak mengubah input sintetis | Nama dan byte tiga file sama sebelum dan sesudah. Path mengandung spasi dan Unicode. Tidak ada Git. Tidak ada pemantauan syscall atau pengujian ACL read-only |

## Batas klaim

Belum ada tes listrik mati, crash proses, dua proses independen, database penuh, integrasi host, installer produk, macOS, Linux atau benchmark repo besar. Uji ini tidak menerbitkan snapshot proyek nyata. P0.4 masih diperlukan untuk menetapkan jawaban acuan manual.
