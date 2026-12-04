# Eksperimen Tahap 2 · Sepsis Cases Event Log

## Dataset dan protokol

Pengujian memakai file resmi **Sepsis Cases — Event Log** oleh Felix Mannhardt (4TU.ResearchData), dari `cases/Sepsis Cases - Event Log.xes`. File berisi **1.050 case, 15.214 event, dan 16 aktivitas**. Case ID diambil dari `concept:name` pada trace. Aktivitas dan timestamp diambil dari `concept:name` dan `time:timestamp` pada event. [Rekaman dataset dan DOI](https://research.tue.nl/en/datasets/sepsis-cases-event-log/)

- SHA-256 file XES lokal yang diuji adalah `b501d2063678b9471e3cb1be04d961f924ae5be6ecc8154701bb57a24c7ae0ab`.
- Lingkungan uji memakai Windows, Python 3.13, PySide6 6.11.3, **PM4Py 2.7.23.13**, dan PuLP 3.3.0.
- Baseline memilih **Semua event** dan **Log lengkap**. Proyeksi mempertahankan batas case, ID trace, urutan event asli, serta nama aktivitas. Tidak ada filter lifecycle, sampling, pengurutan ulang, atau pemetaan aktivitas khusus.
- Kedua algoritma menerima proyeksi log yang sama. Alpha memakai parameter default dan Inductive memakai `noise_threshold=0.0`. Pemanggilan Inductive memakai satu proses.
- Discovery diukur hanya selama pemanggilan miner PM4Py. Tabel di bawah tidak mencampur waktu impor, proyeksi, visualisasi, dan evaluasi. Waktu terukur dapat berbeda antar mesin maupun sesi.
- Pemeriksaan soundness berjalan dengan batas 60 detik agar pengukuran lainnya tetap bisa selesai. Parameter fungsi evaluasi PM4Py tetap default. Skor diukur pada log eksperimen yang sama dengan yang dipakai untuk discovery.

## Log lengkap

| Miner | Case | Event | Place | Transisi berlabel | Transisi τ | Arc | Discovery | Evaluasi |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Alpha | 1.050 | 15.214 | 6 | 16 | 0 | 34 | 0,018 dtk | 13,55 dtk |
| Inductive | 1.050 | 15.214 | 39 | 16 | 34 | 116 | 1,239 dtk | 131,07 dtk |

Kedua model memiliki satu token awal dan satu token akhir.

| Miner | Soundness | Fitness | Precision | Generalization | Simplicity |
|---|---|---:|---:|---:|---:|
| Alpha | Not Sound | 0,265890 | 0,442642 | 0,913179 | 0,478261 |
| Inductive | N/A · batas 60 dtk | 1,000000 | 0,257621 | 0,902453 | 0,622378 |

PM4Py menyatakan Petri net Alpha gagal memenuhi syarat *workflow net*. Pada Inductive, log diagnostik pengujian menunjukkan pemeriksaan berhenti di batas waktu ketika WOFLAN menelusuri *minimal coverability graph*. Empat metrik Inductive tetap berhasil dihitung.

## Subset pengganti untuk soundness

Dari urutan trace XES yang sama, pengujian memakai **10 case pertama, 126 event, dan 13 aktivitas** untuk kedua miner. Pada GUI, pertahankan **Semua event** dan ubah **Batas case** menjadi `10`. Hasil berlaku untuk model yang dibangun dari subset ini.

| Miner | Place | Transisi berlabel | Transisi τ | Arc | Discovery | Evaluasi |
|---|---:|---:|---:|---:|---:|---:|
| Alpha | 8 | 13 | 0 | 20 | 0,002 dtk | 10,82 dtk |
| Inductive | 17 | 13 | 13 | 56 | 0,027 dtk | 19,64 dtk |

| Miner | Soundness | Fitness | Precision | Generalization | Simplicity |
|---|---|---:|---:|---:|---:|
| Alpha | Not Sound | 0,717358 | 0,126984 | 0,535901 | 1,000000 |
| Inductive | Sound | 1,000000 | 0,200676 | 0,570693 | 0,623188 |

PM4Py kembali melaporkan model Alpha gagal memenuhi syarat *workflow net*. Pada model subset Inductive, PM4Py menyatakan model merupakan *workflow net*, setiap place tercakup s-component, dan tidak ada transisi mati.

## Interpretasi

| Aspek | Fungsi yang digunakan | Interpretasi log lengkap |
|---|---|---|
| Soundness | `check_soundness(net, im, fm)` | Memeriksa apakah proses dalam Petri net dapat berakhir dengan semestinya, termasuk perilaku buntu. Alpha dinyatakan Not Sound. Status model penuh Inductive belum ditentukan dalam batas uji. |
| Fitness | `fitness_token_based_replay(log, net, im, fm)["log_fitness"]` | Dengan replay PM4Py, Inductive mencapai 1,000000. Fitness Alpha 0,265890 menunjukkan lebih banyak ketidakcocokan antara model dengan event yang tercatat. |
| Precision | `precision_token_based_replay(log, net, im, fm)` | Precision Inductive 0,257621 lebih rendah dari Alpha 0,442642. Menurut metrik ini model Inductive memberi ruang lebih lebar bagi perilaku tambahan. |
| Generalization | `generalization_tbr(log, net, im, fm)` | Skor kedua model sekitar 0,90. Metrik ini memperkirakan generalisasi dari replay pada log yang sama. Pengujian log terpisah diperlukan untuk mengukur kinerja pada data baru. |
| Simplicity | `simplicity_petri_net(net, im, fm)` | Inductive mendapat skor lebih tinggi dengan metrik derajat arc bawaan. Ukuran ini menilai konektivitas per node, sehingga skor lebih tinggi dapat muncul pada model dengan lebih banyak node. |

Log lengkap memberikan informasi tentang keseluruhan data Sepsis yang tersedia. Subset dipakai untuk menunjukkan hasil soundness yang dapat diselesaikan dalam batas pemeriksaan. Angka setiap cakupan memakai model dan log masing-masing. [Dokumentasi fungsi PM4Py](https://github.com/process-intelligence-solutions/pm4py/blob/release/docs/source/api.rst)

## Reproduksi dan bukti

```powershell
.\.venv\Scripts\python.exe -m tests.verify_sepsis ".\cases\Sepsis Cases - Event Log.xes" --artifacts ".\data\uji-sepsis"
```

Skenario memakai GUI nyata untuk impor, discovery, zoom, ekspor PNG, evaluasi, serta ekspor dan pembacaan ulang CSV. Opsi `--subset` menentukan jumlah case pertama untuk percobaan pengganti ketika soundness log lengkap N/A. Nilai default adalah 10. Folder tujuan menerima screenshot, model PNG, CSV, dan `results.json`.

[Dashboard](screenshots/sepsis_dashboard.png) · [Alpha Petri net](screenshots/sepsis_alpha.png) · [Inductive Petri net](screenshots/sepsis_inductive.png) · [Model Quality](screenshots/sepsis_quality.png) · [Soundness subset Inductive](screenshots/sepsis_subset_quality.png)
