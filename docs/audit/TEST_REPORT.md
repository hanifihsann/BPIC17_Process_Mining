# Bukti eksekusi pengujian audit

| Eksekusi | Hasil lokal |
|---|---|
| `python -m unittest discover -s tests -v` sebelum perubahan | **90 lulus**, 25,300 s. |
| Perintah sama setelah perubahan | **97 lulus**, 179,139 s pada sesi yang juga menjalankan audit lain. |
| `python -m tests.verify_bpic17` sebelum dan sesudah perubahan importir | Kedua run selesai. Seluruh delapan jawaban, mean, bukti #19/#43, reset dan pengulangan hasil cocok. Jumlah baris CSV **25.384 / 13 / 3 / 902** untuk 11.7 C/D/E gabungan, 11.15, 11.18, dan 11.22. |
| `python -m tests.verify_independent` dengan kedua dataset | **9 eksperimen** dan inspeksi XML selesai. Baseline Sepsis, seluruh sweep, subset bersama, Heuristics subset, serta cycle time dan latihan BPIC17 memperoleh hasil aktual. |
| `python -m tests.verify_sepsis … --sweep` | **9 eksperimen GUI** lulus. Model, marking, PNG, diagnostik, CSV, status parsial, pergantian parameter dan event loop dicek. |
| `python -m tests.verify_sepsis` setelah perbaikan kode selesai | **4 eksperimen** Alpha dan Inductive pada log penuh dan subset lulus melalui jalur GUI. |
| `python -m tests.compare_audit_models` | **9/9 cocok** pada toleransi absolut `5e-7`. Laporan mencatat delta per metrik. [CSV](MODEL_QUALITY_COMPARISON.csv) |
| `python -m tests.verify_studio_layout` | Qt offscreen dan Windows native lulus. Windows native 125% diperiksa secara visual. Mode terang/gelap, navigasi keyboard, inspector, zoom, fit dan SVG diperiksa. |
| `python -m pip check` dan `pip-audit` | Dependency konsisten. Pindai awal mencatat 6 advisori unik untuk pip. Setelah upgrade pip, hasil pindai 27 paket tanpa advisori yang dilaporkan. [pip-audit](https://github.com/pypa/pip-audit) |

Ketujuh tes tambahan berada di [`test_audit_regressions.py`](../../tests/test_audit_regressions.py). Cakupan lama ada di [`tests/`](../../tests). Peringatan opsi backend Rust PM4Py dan stack trace sintetis pada tes failure-path muncul dalam log. Keberhasilan setiap suite ditentukan dari exit code dan ringkasan runner.

## Skenario dan pengukuran

| Cakupan | Verifikasi |
|---|---|
| Impor dan statistik | XES aktual, sintetik, `.xes.gz`, file rusak, log kosong, timestamp salah, aktivitas bukan teks, atribut opsional, dan ID duplikat. Raw XML versus PM4Py pada Sepsis memeriksa aktivitas dan timestamp per posisi. |
| Trace generik dan fitness | `A → B → C`, XOR, paralel dengan dua interleaving, self-loop, loop pendek, aktivitas opsional, Unicode, timestamp sama, dan satu event per case. Fixture memeriksa distribusi dan variants yang diketahui, marking, frekuensi dan replay Inductive. |
| Filtering dan state | Semua event, complete, auto, batas case pertama, urutan tetap, cache proyeksi, pergantian miner/parameter/dataset, klik ganda, dan publikasi worker usang ditolak. |
| Evaluasi | Struktur, initial/final marking, empat nilai numerik, validasi tuple, error, isolasi timeout, penghentian child, preservasi metrik lain, dan semua threshold. |
| Visualisasi dan ekspor | Uji net linear memeriksa arah jalur model dan jumlah arc yang digambar di scene. Ekspor PNG dibuka kembali dengan Qt, SVG divalidasi dengan `QSvgRenderer`. CSV kualitas mempertahankan `Status` lama dan `Outcome` baru dengan nilai kosong pada timeout. CSV 11.7 membedakan rata-rata 0 hari dan kategori tanpa durasi. |
| Jendela dan aksesibilitas | Ukuran offscreen 780×540, 1366×768, 1600×900, 1920×1080. Native diperiksa pada 125%. Shortcut, fokus keyboard, tema, tooltip dan accessible name diuji secara parsial. Screen reader belum diuji. |

## Perintah uji

```powershell
$env:QT_QPA_PLATFORM = 'offscreen'
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m tests.verify_bpic17 ".\cases\BPI Challenge 2017.xes"
.\.venv\Scripts\python.exe -m tests.verify_studio_layout ".\cases\Sepsis Cases - Event Log.xes" ".\data\uji-layout-offscreen"
Remove-Item Env:QT_QPA_PLATFORM -ErrorAction SilentlyContinue
.\.venv\Scripts\python.exe -m tests.verify_studio_layout ".\cases\Sepsis Cases - Event Log.xes" ".\data\uji-layout-windows"
.\.venv\Scripts\python.exe -m pip check
```

Jejak angka independen, sweep, dan komparator dapat direproduksi melalui [protokol verifikasi](INDEPENDENT_VERIFICATION.md#reproduksi). File XES, ekspor per case, dan log lokal disimpan di luar berkas Git yang diaudit.
