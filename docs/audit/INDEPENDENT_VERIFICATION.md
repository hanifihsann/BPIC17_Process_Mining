# Verifikasi independen BPIC17 dan Sepsis

Script [verifikasi independen](../../tests/verify_independent.py) mengurai struktur XML dengan `ElementTree` dan membangun ulang proyeksi untuk pemanggilan langsung PM4Py **2.7.23.13**. Script tidak mengimpor modul aplikasi atau Qt. [Skenario GUI](../../tests/verify_sepsis.py) menjalankan aplikasi terintegrasi. Pengujian menggantikan dialog pemilih berkas untuk memberikan path lokal. Importir, worker, PM4Py, viewer, evaluasi dan ekspor tetap berjalan.

## Integritas input

| XES asli | Case | Event | Aktivitas | Variants | Mean durasi (hari) | Pasangan berturut dengan waktu sama | Pengulangan aktivitas dalam case | Pengulangan atribut event datar |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Sepsis | 1.050 | 15.214 | 16 | 846 | 28,469143 | 4.447 | 5.624 | 1 |
| BPIC17 | 31.509 | 1.202.267 | 26 | 15.930 | 21,899606 | 0 | 712.859 | 0 |

SHA-256 Sepsis `b501d2063678b9471e3cb1be04d961f924ae5be6ecc8154701bb57a24c7ae0ab`. SHA-256 BPIC17 `d653a36d36fac668638d65c90b803670bab6e599aa23e3f7dd4f0d5d0b216b1c`. Tidak ada pasangan timestamp menurun pada kedua file lokal. Untuk Sepsis, script membandingkan setiap ID, posisi aktivitas dan instan timestamp antara XML mentah dan EventLog PM4Py. Posisi XML memutus tie. Event berulang tetap dihitung. Start/end dan variants dihitung di script audit. Dashboard dan Overview saat ini menyediakan distribusi, waktu dan durasi, sedangkan Case Explorer menampilkan trace satu per satu.

Perhitungan XML BPIC17 mereproduksi C/D/E **17.228 / 3.720 / 4.436**, 11.15 **13**, 11.18 **3**, dan 11.22 **902 / 31.509**. Mean C/D/E adalah **18,134257 / 16,877526 / 23,510446 hari**. Dua mean terakhir berbeda dari angka ringkas materi. Definisi selisih timestamp tepat dan seluruh trace awal menghasilkan angka GUI. Metadata atau konfigurasi alat yang menghasilkan angka ringkas materi belum tersedia. Untuk fraud, memeriksa `complete` dan resource teridentifikasi menghasilkan angka yang sama dengan referensi Celonis di materi. [Laporan analisis Tahap 1](../test_report.md)

## Baseline dan sweep

Proyeksi Sepsis mempertahankan batas case, ID trace, urutan dan nama aktivitas. Baseline memakai semua **1.050/15.214/16** dan subset memakai **10/126/13** case/event/aktivitas sesuai urutan XES. Kedua miner memperoleh proyeksi yang sama pada tiap cakupan. Heuristics diuji sebagai tambahan pada subset dengan `dependency_threshold=0.5`.

**9/9 eksperimen cocok** antara aplikasi dan PM4Py langsung, termasuk outcome, jumlah struktur, multiplikasi token awal/akhir, serta semua angka. Toleransi absolut **5 × 10⁻⁷** mengikuti ketelitian enam desimal UI. Delta terbesar pada data yang diperiksa adalah **0**. Waktu dikecualikan dari syarat kesamaan. Jumlah dan token kedua jalur dibandingkan. Pengujian terpisah memeriksa topologi diagram terhadap objek yang dievaluasi. [CSV perbandingan](MODEL_QUALITY_COMPARISON.csv)

| Eksperimen | Place/label/τ/arc | Soundness | Fitness | Precision | Generalization | Simplicity | Discovery GUI (s) | Evaluasi GUI (s) |
|---|---|---|---:|---:|---:|---:|---:|---:|
| Alpha penuh, default | 6/16/0/34 | NOT_SOUND | 0,265890 | 0,442642 | 0,913179 | 0,478261 | 0,016 | 13,22 |
| Inductive penuh, 0,00 | 39/16/34/116 | TIMEOUT | 1,000000 | 0,257621 | 0,902453 | 0,622378 | 0,509 | 106,57 |
| Inductive penuh, 0,10 | 31/15/25/92 | TIMEOUT | 0,996331 | 0,418473 | 0,908345 | 0,628319 | 0,276 | 93,88 |
| Inductive penuh, 0,20 | 28/13/22/82 | SOUND | 0,987239 | 0,452476 | 0,879941 | 0,623762 | 0,179 | 54,20 |
| Inductive penuh, 0,30 | 23/9/14/58 | SOUND | 0,945377 | 0,492646 | 0,854632 | 0,657143 | 0,088 | 39,97 |
| Inductive penuh, 0,50 | 23/9/14/58 | SOUND | 0,945377 | 0,492646 | 0,854632 | 0,657143 | 0,109 | 41,97 |
| Alpha, subset 10 | 8/13/0/20 | NOT_SOUND | 0,717358 | 0,126984 | 0,535901 | 1,000000 | 0,002 | 10,37 |
| Inductive 0,00, subset 10 | 17/13/13/56 | SOUND | 1,000000 | 0,200676 | 0,570693 | 0,623188 | 0,022 | 10,77 |
| Heuristics 0,50, subset 10 | 27/13/24/88 | NOT_SOUND | 0,867554 | 0,682692 | 0,413822 | 0,571429 | 0,007 | 10,46 |

Perubahan threshold membatalkan model serta hasil evaluasi sebelumnya. GUI kemudian membuat objek model baru. PM4Py memilih IM pada nol dan IMf pada threshold positif. Implementasi IMf menilai frekuensi relasi relatif terhadap frekuensi lokal, termasuk pada pemecahan rekursif. Kelima eksperimen mengevaluasi **15.214 event**. Pada run ini, simplicity turun dari 0,10 ke 0,20 dan 0,30/0,50 menghasilkan jumlah struktur serta skor yang sama. Kedua observasi mengikuti hasil pengukuran pada XES ini. [API PM4Py](https://github.com/process-intelligence-solutions/pm4py/blob/2.7.23/docs/source/api.rst)

## Soundness dan empat metrik

- **Soundness.** WOFLAN memeriksa prasyarat workflow net, lalu proper completion, kemampuan menuju akhir, serta transisi mati melalui struktur, marking, dan analisis reachability/coverability. Siklus pada diagram dapat sah. Deadlock atau livelock yang menghilangkan kemampuan mencapai final marking merupakan masalah. Pada Alpha, secara independen terdapat satu source dan satu sink dengan masing-masing satu token awal/akhir, tetapi tujuh transisi berada di luar rute source–sink. WOFLAN mengembalikan `Not Sound` pada tahap workflow net. Pada Inductive baseline, diagnostic trace mencapai `minimal_coverability_graph` setelah workflow net dan cakupan s-component diperiksa. Proses dihentikan pada batas waktu sehingga proper completion dan liveness belum memperoleh putusan. Pada subset dan beberapa threshold, WOFLAN selesai dan mengembalikan `Sound`. Inductive Miner secara teori membangun process tree block-structured yang, dengan operator dan translasi Petri net yang sesuai, menghasilkan workflow net sound. Verifikasi runtime tetap menampilkan hasil yang benar-benar dikembalikan WOFLAN. [Leemans, Fahland dan van der Aalst](https://leemans.ch/publications/papers/pn2013leemans.pdf)
- **Fitness.** PM4Py melakukan token-based replay. Fitness log ialah `0,5 × (1 − missing/consumed) + 0,5 × (1 − remaining/produced)` dari agregat token. Nilai ini berbeda dari mean trace fitness dan persentase trace yang fit sempurna. Fitness tinggi Inductive selaras dengan representasi log yang lebih fleksibel, termasuk transisi τ. Alpha classic tidak menambah transisi silent dan kesulitan merepresentasikan pola seperti short loops dan perilaku tak terlihat.
- **Precision.** PM4Py menghitung ETConformance berbasis token replay dengan membandingkan perilaku aktif dan escaping edges pada prefiks. Prefiks yang gagal direplay dapat tidak berkontribusi. Precision Alpha yang lebih tinggi perlu dibaca bersama fitness 0,265890 dan status Not Sound. Angka tersebut tidak memadai untuk menyatakan Alpha lebih representatif. Inductive baseline mengizinkan lebih banyak perilaku tambahan menurut metrik ini.
- **Generalization.** PM4Py menghitung frekuensi setiap transisi yang diaktifkan oleh replay dan memberi penalti `1/√n`, atau `1` bagi transisi tidak aktif. Penghitungan mencakup transisi silent ketika aktif. Angka ini diturunkan dari log eksperimen yang sama sehingga tidak mengukur akurasi pada pasien atau log baru.
- **Simplicity.** Default `k=2` di `arc_degree.py`. Rata-rata derajat `2 × arc / (place + semua transisi)`. Alpha `68/22` memberi `1/(1 + max(68/22 − 2, 0)) = 0,478260870`. Inductive `232/89` memberi `0,622377622`. Transisi τ termasuk dalam 89 node. Semua sembilan model juga diperiksa manual dengan toleransi `10⁻¹²` terhadap PM4Py.

Source versi yang divalidasi berada di wheel terinstal `pm4py` dalam `discovery.py`, `analysis.py`, `conformance.py`, `algo/discovery/inductive/variants/imf.py`, `algo/analysis/woflan/algorithm.py`, dan varian `token_replay.py`, `etconformance_token.py`, `token_based.py`, serta `arc_degree.py` pada `algo/evaluation`. [Distribusi PM4Py 2.7.23.13](https://pypi.org/project/pm4py/2.7.23.13/)

## Reproduksi

```powershell
New-Item -ItemType Directory -Force .\data\audit | Out-Null
.\.venv\Scripts\python.exe -m tests.verify_independent ".\cases\Sepsis Cases - Event Log.xes" ".\data\audit\independent.json" --bpic17 ".\cases\BPI Challenge 2017.xes"
.\.venv\Scripts\python.exe -m tests.verify_sepsis ".\cases\Sepsis Cases - Event Log.xes" --sweep --artifacts ".\data\audit\gui"
.\.venv\Scripts\python.exe -m tests.compare_audit_models ".\data\audit\independent.json" ".\data\audit\gui\results.json" ".\data\audit\comparison.csv"
```

Gunakan baseline 60 detik untuk menyamakan waktu batas. Hasil `TIMEOUT` dapat berubah jika perangkat menyelesaikan pemeriksaan dalam batas. Komparator akan menandai perbedaan itu untuk diperiksa. Eksperimen threshold positif dan subset memiliki label terpisah dari baseline wajib. [Komparator](../../tests/compare_audit_models.py)
