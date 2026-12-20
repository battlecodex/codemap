# P1.2 · Inventaris lokal

18 Desember 2026 · [Scanner](../../../skills/read-codebase/scripts/inventory.py) · [Matcher](../../../skills/read-codebase/scripts/ignore_rules.py) · [Tes](../../../tests/test_inventory.py) · [Kontrak](../../contracts.md)

**P1.2 selesai.** Scanner dapat dipakai dari salinan skill tanpa checkout pengembang. Hasil hanya dikirim ke stdout. Semua pengujian menggunakan input sintetis atau paket skill sendiri. Tidak ada akses ke proyek contoh privat.

## Reproduksi

```powershell
python -B -m unittest discover -s tests -v
python -B -I skills/read-codebase/scripts/read_codebase.py --root skills/read-codebase --inventory
python -B docs/verification/P0.2/check_examples.py
python -B docs/verification/P0.4/check_acceptance.py
```

| Lingkungan | Hasil |
|---|---|
| Windows AMD64, Python 3.12.10 | 27 tes, 26 lulus dan 1 dilewati, 21,258 detik. Windows tidak memberikan izin membuat symlink file, termasuk saat percobaan ulang di luar sandbox |
| Linux container, Python 3.12.15 | 27 dari 27 lulus, 41,772 detik, termasuk symlink file dan direktori nyata. Durasi suite mencakup pembuatan subprocess |
| Skill Creator quick_validate.py | Skill is valid! PyYAML 6.0.3 hanya dipasang sementara di direktori pengembangan untuk validator |
| Inventaris paket skill | Lima file eligible, tiga Python, satu Markdown dan satu YAML. Tidak ada framework yang dideklarasikan atau snapshot yang dibuat |

Perintah Linux yang dijalankan dari PowerShell menggunakan image yang sudah tersedia secara lokal. Kedua bind mount hanya baca, container tidak mendapat akses jaringan dan salinan uji berada di tmpfs.

```powershell
docker run --rm --pull=never --network none --read-only --cap-drop ALL --security-opt no-new-privileges --user 65534:65534 --tmpfs /tmp:rw,noexec,nosuid,size=96m --mount "type=bind,source=$PWD\skills,target=/src/skills,readonly" --mount "type=bind,source=$PWD\tests,target=/src/tests,readonly" python:3.12-slim python -I -B -c "import shutil,os,unittest,sys;print(sys.version);shutil.copytree('/src','/tmp/test');os.chdir('/tmp/test');suite=unittest.defaultTestLoader.discover('tests');sys.exit(not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful())"
```

## Bukti per perilaku

| Harapan | Pemeriksaan dan hasil |
|---|---|
| Tidak membaca input terlarang | Spy pada pembaca hanya melihat .gitignore dan ok.py dalam fixture pengecualian. Marker sintetis dan nama privat yang diuji tidak muncul di keluaran. Hardlink ke .env tidak dibuka |
| Menjaga target | Audit hook Python pada subprocess tidak mendeteksi pembukaan untuk tulis, operasi mutasi yang diawasi, eksekusi perintah atau koneksi jaringan. Nama dan hash file pada uji CLI sama sebelum dan sesudah. Ini bukan audit semua syscall OS |
| Menghindari traversal lewat link | Junction ke luar dan loop pada Windows dilewati. Metadata symlink disimulasikan di kedua platform. Uji file yang diganti menolak identitas baru sebelum open |
| Ignore tanpa Git | Aturan lokal bertingkat, root anchor, direktori, negasi, pola **, kelas karakter, komentar, escape dan aturan tambahan dibuktikan pada fixture. File kontrol rusak memblokir pembacaan subtree |
| Batas dan dukungan nama | File tepat 1 MiB diterima dan file lebih besar dikecualikan. Byte nol di luar 8 KiB awal, encoding rusak, folder berspasi, nama Unicode dan benturan normalisasi diperiksa |
| Deteksi stack | Fixture mendeklarasikan Next.js, React, FastAPI dan SQLAlchemy. Dependensi tak dikenal, komentar dan JSON nonmanifest tidak menghasilkan sinyal palsu. Dua inventaris identik memberi hasil sama |
| Kegagalan terbatas | Simulasi PermissionError untuk file dan direktori, manifest rusak dan aturan ignore tak terbaca. CLI membedakan exit code 0, 2 dan 1. Hasil tidak mengeluarkan pesan exception privat |
| Isolasi CLI | Salinan skill dari direktori instalasi lain tetap berfungsi dengan -I -B walau target memiliki inventory.py palsu. --check tetap lulus saat .gitignore tidak valid. Kombinasi flag ambigu ditolak |

## Catatan review

- Tes pertama sebelum implementasi gagal karena modul inventory belum ada. Aturan awal juga terlalu luas pada nama auth.py. Pengecualian dipersempit agar kode auth.py bisa diperiksa dan auth.json tetap dikecualikan. Kasus ini memiliki uji regresi.
- Kebijakan ukuran 1 MiB dan format UTF-8 adalah pilihan awal untuk membatasi biaya baca. Pola ignore mengikuti subset dokumentasi [Git](https://git-scm.com/docs/gitignore). Pemeriksaan file mengacu pada [os](https://docs.python.org/3.12/library/os.html) dan [pathlib](https://docs.python.org/3.12/library/pathlib.html) Python 3.12.
- Tidak tersedia akses Jev melalui OpenRouter dalam sesi ini. Tidak ada konsultasi Jev atau provider pengganti. Implementasi mengikuti keputusan pustaka standar P0.3.
- Belum diuji pada macOS, dengan izin symlink file asli Windows, seluruh kombinasi aturan Git atau beban besar. Tidak ada klaim mendeteksi rahasia sembarang dalam file yang diizinkan. Inventaris belum menganalisis AST atau menjamin konsistensi saat sumber berubah bersamaan. P1.3 menangani hash dan penyimpanan awal.
