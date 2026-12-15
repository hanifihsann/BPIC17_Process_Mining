# Performa, responsivitas dan lifecycle worker

Pengujian memakai Windows, Intel Core i5-13450HX 16 logical CPU, RAM sekitar 11,7 GiB, Python 3.13, PySide6 6.11.3 dan PM4Py 2.7.23.13. Angka berikut adalah waktu dinding dari beberapa run. Audit GUI, script independen dan tes regresi sebagian berjalan bersamaan sehingga angka tidak dipakai sebagai perbandingan throughput terkontrol.

| Operasi | Hasil terukur | Cakupan |
|---|---|---|
| Impor BPIC17 sebelum perubahan | 94,74 s | XES sekitar 579 MB, 31.509 case, 1.202.267 event. Parser melakukan satu pass tambahan untuk menghitung progress terminal. |
| Impor BPIC17 sesudah perubahan | 83,68 s | File dan hasil sama. `show_progress_bar=False` menghapus counting pass di parser `iterparse`. Status tahap impor dan overview tetap tersedia. Selisih merupakan observasi tunggal. |
| 11.7, 11.15/11.18, dan 11.22 sesudah perubahan | 6,22 / 4,58 / 6,35 s | Run GUI BPIC17 lengkap, termasuk penghitungan ulang dan ekspor yang divalidasi terpisah. |
| Alpha baseline GUI | discovery 0,016 s · evaluasi 13,22 s | Timer Qt menerima 280 tick interval target 40 ms. Jeda terbesar 0,159 s. |
| Inductive 0,00 GUI | discovery 0,509 s · evaluasi 106,57 s | Timer menerima 2.262 tick. Jeda terbesar 0,273 s. Waktu evaluasi termasuk batas 60 s soundness dan empat replay/metrik. |
| Inductive sweep GUI | discovery 0,088–0,276 s · evaluasi 39,97–93,88 s | Untuk threshold 0,10–0,50. Log penuh sama di setiap run. |
| Startup konstruksi shell Windows | 0,763 s | Skala native 125%. Pengukuran dimulai saat konstruksi shell, tanpa startup interpreter atau impor log. |

[Waktu GUI, waktu independen, dan telemetry timer per run](MODEL_QUALITY_COMPARISON.csv)

## Jalur eksekusi dan pengendalian state

- Impor/overview, discovery, evaluasi dan ekspor berjalan di `TaskThread`. MainWindow menolak operasi fitur kedua saat sibuk. `QThread.finished` diterima lewat koneksi queued, lalu thread dijadwalkan untuk dibersihkan. Impor menjaga tombol tetap disabled hingga thread selesai dibersihkan. Window menunggu task aktif saat ditutup. Case Explorer memiliki worker indeks sendiri dan menunggunya pada `aboutToQuit`. [Main window](../../gui/main_window.py) · [Worker](../../gui/workers.py) · [Case Explorer](../../gui/pages/case_explorer_page.py)
- Proyeksi dicache berdasarkan objek dataset aktif, cakupan event, dan batas case. Algoritma serta threshold mengubah model, bukan isi proyeksi. Pengaturan berubah menghapus model dan hasil kualitas. `AppState` menolak hasil worker ketika objek dataset yang memulainya sudah tidak aktif. Model Quality memeriksa identitas objek model untuk menampilkan hasil. [AppState](../../gui/app_state.py) · [Discovery](../../gui/pages/process_discovery_page.py) · [Model Quality](../../gui/pages/model_quality_page.py)
- WOFLAN berjalan pada proses spawn, dengan pipe satu arah. Poll 60 s mengembalikan `TIMEOUT`, lalu proses di-join, diterminasi jika masih hidup, dan di-join kembali. Tes timeout 1 ms memeriksa bahwa himpunan child aktif Python kembali ke semula dan empat metrik tetap tersedia. Jalur diagnostik terpisah mengamati Inductive penuh mencapai minimal coverability graph sebelum proses dihentikan. [Implementasi soundness](../../modules/process_discovery.py)
- Progress GUI menunjukkan fase pekerjaan. Pengukuran timer menggambarkan responsivitas event loop selama evaluasi. Tick tetap muncul untuk kesembilan eksperimen. Jeda ratusan milidetik masih mungkin pada proses CPU-bound. Pan, pemilihan, pembangunan scene dan snapshot Qt tetap memakai thread GUI sesuai peran QWidget. Viewer padat bisa memerlukan fit ulang atau zoom.

## Batas validitas

Timeout saat ini hanya melindungi soundness dan dapat diatur dari API `evaluate_model`. GUI menggunakan 60 s. Import, discovery dan komputasi keempat metrik tidak dapat dibatalkan dari GUI. Menutup aplikasi saat tugas berjalan menunggu tugas tersebut selesai. Uji ini tidak menetapkan batas RAM untuk XES/gzip dan belum mencakup soak test, profiling retensi heap, atau paket deployment di OS lain.
