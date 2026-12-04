# Dokumentasi Proyek Tahap 2

## Cakupan implementasi

Halaman **Process Discovery** memakai satu proyeksi event dari dataset aktif untuk seluruh miner. Pilihan cakupan yang tersedia adalah:

- `auto`: memakai event lifecycle `complete` bila atribut tersebut tersedia;
- `complete`: hanya event lifecycle `complete`;
- `all`: seluruh event pada trace.

Alpha Miner dan Inductive Miner memakai parameter baseline tugas. Heuristics Miner tetap tersedia sebagai fitur tambahan dari pengembangan sebelumnya. Semua model dibuat melalui PM4Py dan divisualisasikan di GUI dengan place, transition, arc, initial marking, dan final marking.

## Correctness dan kualitas model

Untuk setiap model yang berhasil dibuat, aplikasi memanggil fungsi PM4Py berikut:

| Hasil | Fungsi PM4Py |
|---|---|
| Soundness | `pm4py.check_soundness(net, im, fm)` |
| Fitness | `pm4py.fitness_token_based_replay(log, net, im, fm)` dan mengambil `log_fitness` |
| Precision | `pm4py.precision_token_based_replay(log, net, im, fm)` |
| Generalization | `pm4py.generalization_tbr(log, net, im, fm)` |
| Simplicity | `pm4py.simplicity_petri_net(net, im, fm)` |

Hasil ditampilkan pada tabel perbandingan dan pada tab masing-masing miner. Kegagalan evaluasi ditampilkan sebagai `N/A` beserta pesan kesalahan di data hasil; kegagalan tidak diganti dengan angka nol.

Waktu discovery dicatat terpisah dari waktu evaluasi. Hasil juga mencatat jumlah case/event sumber, jumlah case/event setelah proyeksi, parameter dependency/noise, dan versi PM4Py.

## Protokol eksperimen Sepsis

1. Pilih file Sepsis Cases Event Log `.xes` atau `.xes.gz` yang sudah didekompresi melalui **Import Dataset**.
2. Pastikan ringkasan impor menampilkan case, event, aktivitas, case ID, timestamp, dan lifecycle.
3. Gunakan cakupan `complete` atau `auto` secara konsisten untuk Alpha dan Inductive.
4. Jalankan discovery pada halaman **Process Discovery** dengan dependency `0.50` dan noise `0.00` untuk baseline.
5. Simpan screenshot ringkasan, tab Alpha, dan tab Inductive. Catat jumlah case/event, parameter, versi PM4Py, waktu discovery, soundness, serta empat metrik.

Dataset Sepsis tidak disimpan di repository karena merupakan data eksternal. Pengujian unit menggunakan event log sintetis; pengujian dataset Sepsis harus dilakukan sebelum rekaman video demonstrasi.

## Pengujian implementasi

Test `tests/test_process_discovery.py` mencakup:

- konsistensi proyeksi event untuk ketiga miner;
- propagasi dependency threshold dan noise threshold;
- soundness dan empat metrik PM4Py;
- representasi eksplisit `N/A` saat evaluasi gagal;
- lifecycle filtering, reset/rerun, navigasi GUI, dan ekspor PNG.

Jalankan pengujian dengan:

```powershell
$env:QT_QPA_PLATFORM="offscreen"
.\.venv\Scripts\python.exe -m unittest tests.test_process_discovery -v
```
