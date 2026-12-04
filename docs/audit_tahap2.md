# Audit integrasi Tahap 2

Audit dimulai dari `main` di `b1df4ec`. Dokumen acuan yang tersedia adalah [konversi Markdown instruksi dosen](Instruksi_Proyek_Tahap_2_Sepsis_PM4Py.md), [laporan Tahap 1](test_report.md), dan aturan eksperimen Exercise 11.10. Audit baseline menjalankan **83 tes lulus** sebelum perubahan.

## Matriks awal dan tindak lanjut

| Area | Status awal | Perubahan dan bukti akhir |
|---|---|---|
| Entry point dan state | Sudah berfungsi | `main.py` memasang halaman pada satu `MainWindow`. `gui/app_state.py` mengikat hasil pada identitas dataset dan mengabaikan hasil worker lama. Dipakai juga oleh discovery dan evaluasi. |
| F01–F07 Tahap 1 | Sudah berfungsi | Impor, Overview, delapan jawaban, bukti Case Explorer, ekspor CSV, reset dan re-run diverifikasi ulang pada BPIC17 penuh. [Catatan revisi](revisi_tahap1.md) |
| General-purpose XES | Ada tetapi bermasalah | Impor umum dan jumlah atribut sudah ada. Preset sekarang menjelaskan aktivitas yang diperlukan dan menolak log yang tidak cocok. Dataset Sepsis dan fixture gzip diuji. Atribut lifecycle dan resource tetap opsional untuk fitur umum. |
| F08 · Impor dan status | Ada tetapi bermasalah | Pemilih membuka `.xes` dan `.xes.gz`. Halaman impor menampilkan case, event, aktivitas unik, dan validasi atribut. Gagal impor mempertahankan log aktif. |
| F09 · Discovery satu model | Ada tetapi bermasalah | Model PM4Py sudah tersedia, tetapi GUI selalu menjalankan tiga miner. GUI kini menjalankan Alpha atau Inductive secara terpisah pada proyeksi yang sama. Heuristics tetap dapat dipilih. |
| F10 · Viewer | Sudah berfungsi | Viewer Qt yang sudah ada dipakai untuk Petri net dan marking. Kontrol dipadatkan, layout vertikal mengikuti ukuran node, dan rasterisasi PNG dipindahkan ke worker. Zoom, pencarian fokus, fit, pan, dan ekspor diperiksa. |
| F11 · Soundness | Ada tetapi bermasalah | Pemanggilan PM4Py sudah ada. Proses terpisah memberi batas waktu untuk pemeriksaan yang mahal. GUI membedakan `Not Sound` dari `N/A` serta menampilkan diagnostik PM4Py jika tersedia. |
| F12 · Kualitas model | Ada tetapi bermasalah | API PM4Py sudah dipakai. Evaluasi kini aksi eksplisit untuk model aktif, empat metrik ditampilkan terpisah, dan ekspor menyertakan provenance. Satu kegagalan tidak menghapus metrik lain. |
| Eksperimen Sepsis asli | Belum teruji | Kedua model dan empat metrik dihitung pada log lengkap dari folder `cases`. Soundness Alpha selesai dan Inductive mencapai batas waktu. Kedua status juga diperiksa pada subset. [Hasil eksperimen](tahap2.md) |
| Dashboard dan jalan pintas | Belum tersedia | `gui/pages/dashboard_page.py` memakai data nyata untuk KPI dan frekuensi aktivitas. Navigasi dikelompokkan untuk pekerjaan umum, analisis proses, preset BPIC17, dan utilitas. |

## Temuan UI

| Prioritas | Temuan | Penyelesaian yang diuji |
|---|---|---|
| Critical | Operasi soundness berpotensi menahan antrean tanpa batas pada model kompleks. | Worker melaporkan tahap jalan. Soundness menggunakan proses dengan batas 60 detik sehingga pemeriksaan lain dapat diteruskan. |
| High | Pilihan miner, hasil visual, dan hasil kualitas sukar diikuti karena ketiga miner berjalan dalam satu rangkaian. | Satu model per eksekusi, satu aksi evaluasi, detail eksperimen, dan hasil yang diinvalidasi jika konfigurasinya berubah. |
| High | Diagram rapat dan panel kontrol dapat menyisakan ruang kecil untuk model. | Canvas menerima ruang terbesar. Viewer menata jarak berdasarkan dimensi node serta menyediakan zoom 100%, fit, fokus aktivitas, dan jendela besar. |
| Medium | Navigasi datar menyamarkan perbedaan fitur XES umum dan latihan BPIC17. | Navigasi berkelompok dan status preset berdasarkan aktivitas aktual. Jalur dari impor ke evaluasi punya pintasan. |
| Medium | Kualitas model sebelumnya diringkas dalam tabel tanpa alasan kegagalan yang mudah ditemukan. | Kartu metrik, status soundness, diagnostik yang dapat dibuka, dan CSV untuk reproduksi. |
| Low | Toolbar viewer memiliki label yang terpotong pada jendela kompak. | Teks tombol dan pemilih aktivitas dipadatkan dengan tooltip serta nama aksesibel. |

## Pengujian ulang

- Suite unit dan integrasi akhir lulus **88 tes**, mencakup parsing XES/gzip, analisis Tahap 1, model dan marking PM4Py asli, soundness tuple, N/A per metrik, timeout, cakupan log kosong dan recovery, perpindahan dataset dan miner, zoom, serta ekspor.
- Skenario GUI native BPIC17 memverifikasi semua jawaban, posisi bukti, hitung ulang, dan jumlah baris CSV.
- Skenario GUI native Sepsis memverifikasi alur impor dari path yang diberikan ke pemilih berkas, keyboard pada sidebar, status impor, ketidakcocokan preset, trace umum, kedua model, fit/zoom, PNG, CSV, dan event loop Qt yang tetap memproses timer selama evaluasi. Uji tambahan menjalankan Heuristics dari GUI pada Sepsis penuh.
- Uji layout Qt offscreen memastikan tombol utama dan kontrol viewer terlihat pada ukuran jendela **1366 × 768**, **1920 × 1080**, **1093 × 614**, dan **780 × 540**. Pemeriksaan visual Windows berjalan pada skala **125%**, dengan ukuran jendela besar mengikuti batas monitor. Pada ukuran kompak, sidebar dapat digulir dan label model padat dapat diperiksa lewat fokus aktivitas atau jendela besar.
- `pip check` memeriksa konsistensi dependency. PM4Py dapat mengeluarkan pesan untuk parser XES opsional atau fixture rusak. Aplikasi menangani kegagalan impor secara terpisah.

### Tahapan

| Fase | Hasil kerja |
|---|---|
| 0 · Audit | Inventaris fitur dan 83 tes baseline selesai. |
| 1 · Revisi Tahap 1 | Gzip, jumlah aktivitas, dan pengaman preset terintegrasi. Masukan kelas belum terdokumentasi di workspace. |
| 2 · Discovery | Miner satu per satu, log penuh/subset, metadata, viewer, dan PNG diverifikasi. |
| 3 · Kualitas | Soundness dan empat metrik memakai PM4Py pada model yang sama. Timeout Inductive penuh dicatat sebagai N/A. |
| 4 · UI/UX | Dashboard, navigasi, workspace model, dan halaman evaluasi ditata ulang. |
| 5 · QA | Suite, regresi BPIC17, dan eksperimen GUI Sepsis dijalankan. |
| 6 · Dokumentasi | README, catatan revisi, hasil eksperimen, dan [daftar luaran teknis](luaran_teknis_tahap2.md) tersedia. |
