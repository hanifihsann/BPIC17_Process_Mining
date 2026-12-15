# Audit teknis dan akademis Process Intelligence Studio

**Verdict akhir · READY WITH LIMITATIONS**

Delapan jawaban BPIC17 dan baseline Exercise 11.10 dapat direproduksi. Pada log Sepsis lengkap, Alpha menghasilkan **Not Sound** dan Inductive menghasilkan **N/A · Timeout** dengan empat metrik tersedia untuk keduanya. Kesembilan konfigurasi GUI cocok dengan panggilan langsung ke PM4Py 2.7.23.13. Kepatuhan administratif, masukan kelas asli dan ketahanan jangka panjang pada log arbitrer masih memiliki celah bukti. [Matriks instruksi](REQUIREMENT_TRACEABILITY.md) · [Verifikasi independen](INDEPENDENT_VERIFICATION.md) · [CSV](MODEL_QUALITY_COMPARISON.csv)

Audit dimulai dari `69c826e`. Sebelum perubahan, 90 tes lulus pada jalur yang sudah dicakup. Pemeriksaan kode dan uji tambahan menemukan masukan bertipe salah yang lolos validasi, status sukses yang ambigu, dua representasi durasi yang tertukar, satu jalur soundness tanpa batas, dan overhead impor. Setelah perubahan, 97 tes lulus. Source Stage 1 dan Stage 2 tetap terintegrasi di `main.py`. Semua perhitungan yang memerlukan PM4Py memakai API versi terpasang dan dataset aktif.

## Verdict per kategori

| Kategori | Status | Bukti | Catatan |
|---|---|---|---|
| Integritas data | PASS | XML mentah versus parser, posisi timestamp dan event, count, durasi dan latihan pada XES asli | Lifecycle filter dan pembatas memilih proyeksi pada log aktif. Nilai XES asli tetap dipertahankan. |
| Kebenaran algoritma | PASS | GUI dan pemanggilan PM4Py langsung pada Alpha, Inductive dan Heuristics | Tiga miner memakai parameter aktual. Heuristics diuji pada subset dan fixture, di luar baseline wajib. |
| Kebenaran metrik | PASS | Empat skor cocok pada sembilan konfigurasi. Arc degree simplicity dihitung manual. | Precision dan generalization perlu dibaca dengan batas interpretasi replay. |
| Soundness checking | PASS | Outcome dipisahkan, Boolean tuple diuji, WOFLAN didiagnosis dan subprocess timeout dibersihkan | Putusan Inductive penuh belum tersedia dalam 60 s. |
| Visualisasi Petri net | PASS | `_model_summary`, scene Qt dan ekspor PNG/SVG | Scene memuat arc terarah dan dua marking. Saat fit penuh, model yang padat membutuhkan zoom untuk membaca aktivitas. |
| Kepatuhan Tahap 1 | PARTIAL | F01–F07 berfungsi, hasil BPIC17 cocok, bukti teknis lengkap | Keberadaan PDF sumber dan bukti pengumpulan eksternal belum terverifikasi. |
| Kepatuhan Tahap 2 | PARTIAL | F08–F12, konfigurasi, hasil model dan dokumentasi tersedia | Masukan kelas asli dan pengumpulan eksternal belum terverifikasi. |
| General-purpose | PASS | Dua dataset asli dan delapan pola sintetis. Input salah ditolak. | Aplikasi menerima XES/XES.gz. Impor CSV dan ringkasan variants pada GUI berada di luar fitur implementasi. |
| Performa | PARTIAL | BPIC17 penuh, timer GUI, subprocess soundness, pengurangan pass impor | Replay tetap mahal. Pengukuran memori longitudinal dan batas atas kapasitas belum tersedia. |
| Stabilitas | PARTIAL | Kegagalan impor, ekspor, timeout dan pergantian dataset diuji | Pembatalan PM4Py non-soundness dan soak test belum tersedia. |
| Keamanan | PARTIAL | Pemeriksaan parser, alur path, ekspor dan dependency, serta input rusak | Ancaman di luar ruang lingkup dan hardening untuk XES/gzip berukuran ekstrem belum diverifikasi. |
| UI/UX | PARTIAL | Tema, tampilan native, navigasi keyboard, inspeksi dan pesan kegagalan diuji | Screen reader belum diperiksa. Diagram besar perlu zoom atau viewport yang mencukupi. |
| Automated testing | PASS | 97 tes lulus, dua XES aktual, sembilan eksperimen GUI dan baseline final | Harness memilih path tanpa mengubah isi file, worker atau metrik. [Laporan uji](TEST_REPORT.md) |

## Temuan tervalidasi dan perbaikan

| ID dan severity | Lokasi | Akar masalah, dampak, dan bukti | Perbaikan dan regresi |
|---|---|---|---|
| A1 · HIGH | `modules/data_loader.py:72,96,379` | Aktivitas XES dulu hanya diperiksa kosong. `pandas.to_datetime` menerima timestamp numerik sebagai waktu epoch. Aktivitas nonteks dapat lolos import dan gagal saat discovery. Angka waktu dapat memberi durasi yang tampak sah dengan tipe yang salah. | Validasi aktivitas teks dan waktu parseable. `test_xes_bad_types_empty_and_malformed` mencakup kedua jenis kesalahan. |
| A2 · HIGH | `modules/process_discovery.py:145,203,231` | Helper multi-miner lama memanggil WOFLAN langsung dan berpotensi tertahan tanpa batas. Inductive Sepsis penuh benar-benar mencapai batas WOFLAN pada model yang ditemui. | Semua jalur evaluasi memakai `evaluate_model` dan proses spawn bounded. Tes timeout memeriksa child berhenti dan skor lain tetap tersedia. |
| A3 · MEDIUM | `gui/pages/model_quality_page.py:184`, `gui/main_window.py:447`, `modules/export_csv.py:136` | Timeout dan error sama-sama `N/A`. Ringkasan dan status global memberi nada sukses meski empat skor saja selesai. Interpretasi correctness dan audit CSV dapat rancu. | Outcome eksplisit dalam GUI/CSV dan status selesai sebagian. `verify_sepsis` memeriksa outcome dan status pada run yang benar-benar timeout. |
| A4 · MEDIUM | `modules/exercise_117.py:379`, `gui/pages/exercise_117_page.py:442`, `modules/export_csv.py:31` | Mean fallback nol ditampilkan untuk kategori tanpa durasi. `0 hari` juga merupakan nilai riil pada event bertimestamp sama. | Bawa jumlah durasi valid ke UI/CSV. `test_117_empty_group_is_distinguished_from_zero_day_mean` memastikan `N/A` berbeda dari `0.0000`. |
| A5 · MEDIUM | `modules/data_loader.py:379`, PM4Py `objects/log/importer/xes/variants/iterparse.py:437` | Jalur PM4Py default melakukan satu pass tambahan untuk total progress terminal pada file besar. GUI sendiri memakai status tahap. | Pilih `iterparse` eksplisit, pertahankan urutan file dan nonaktifkan progress terminal. Impor BPIC17 sesudah perubahan lulus dengan hasil sama. [Performa](PERFORMANCE_REPORT.md) |
| A6 · MEDIUM | `.venv` dan prosedur instalasi di [README](../../README.md#mulai-di-windows) | `pip-audit` menampilkan 12 entri, 6 advisori unik pada pip 25.1.1. Pip digunakan untuk instalasi dependency, bukan analisis XES. Paket runtime yang dipindai tidak memunculkan advisori. | Perbarui pip menjadi 26.3.1 dan dokumentasikan versi minimum perbaikan 26.2. Pemindaian ulang seluruh 27 paket tidak melaporkan kerentanan yang dikenal. [Changelog pip](https://pip.pypa.io/en/stable/news/) |

Tidak ditemukan metrik hardcoded, model dummy, penggantian proses soundness dengan asumsi miner, atau pengambilan hasil dataset lain pada jalur yang diuji. Audit tidak mengubah nilai eksperimen agar cocok dengan target observasi. [Changelog](CHANGELOG_AUDIT.md)

## Keamanan dan kualitas kode

- Impor berangkat dari path lokal dan memeriksa tipe berkas sebelum PM4Py. Backend yang terpasang memakai lxml 6.1.3/libxml2 2.11.9 dengan `no_network=True`, `load_dtd=False`, `resolve_entities='internal'`, dan `huge_tree=False` pada `iterparse` default. Audit meninjau pengaturan dan menguji XES rusak normal. Ekspansi internal serta batas resource belum diuji secara ofensif. Aplikasi belum memberi batas ukuran XES/gzip atau isolasi proses impor.
- Audit source runtime tidak menemukan `eval`, `exec` Python untuk evaluasi ekspresi, `shell=True`, atau pemuatan pickle pengguna. `multiprocessing` menserialisasi net, marking dan hasil di antara proses yang dibuat aplikasi. CSV ditulis ke temporary file lokal lalu mengganti tujuan secara atomik setelah penulisan selesai. Untuk spreadsheet, impor kolom teks sebagai teks karena aplikasi mempertahankan nilai sumber dalam CSV. Log kegagalan lokal bisa menyertakan nama/path berkas atau pesan parser. Hapus informasi sensitif sebelum membagikannya.
- Validasi data, operasi PM4Py dan render Qt terpisah. Terdapat pengulangan helper parsing dan null checking pada modul latihan dan beberapa jalur widget standalone. Audit tidak menyimpulkan bahwa penghapusan helper tersebut aman karena tes masih menggunakan jalur standalone. Cache Case Explorer memakai referensi lemah atau pengosongan saat dataset berubah. Audit tidak mengukur retensi jangka panjang.

## Batasan yang relevan saat presentasi

Gunakan **Semua event**, **Log lengkap**, Alpha default dan Inductive **0,00** untuk baseline. Bacakan Inductive penuh sebagai **pemeriksaan belum memberi putusan dalam 60 detik**. Empat metriknya tetap dapat dibaca. Jika perlu menunjukkan verifikasi yang selesai, pakai subset 10 case yang sama pada kedua miner dan tampilkan labelnya. Jelaskan trade-off fitness dan precision, serta gunakan zoom dan marking untuk membaca Petri net. Siapkan waktu sekitar 1–2 menit untuk evaluasi Inductive penuh di mesin audit. [Reproduksi teknis](INDEPENDENT_VERIFICATION.md#reproduksi)
