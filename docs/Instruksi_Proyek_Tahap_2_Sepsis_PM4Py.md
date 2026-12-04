# INSTRUKSI PROYEK KELOMPOK

# TAHAP 2 — Process Discovery dan Evaluasi Kualitas Model

**Pengembangan aplikasi desktop process mining berbasis PM4Py · Studi kasus Exercise 11.10 (Sepsis Cases Event Log)**

| Aspek | Ketentuan |
|---|---|
| Kelompok | Empat mahasiswa; melanjutkan aplikasi dan kelompok Tahap 1 |
| Teknologi | Python dan PM4Py; aplikasi desktop dengan antarmuka grafis (GUI) |
| Dataset pengujian | Sepsis Cases — Event Log (XES), sesuai Exercise 11.10 |
| Pengumpulan | URL video demonstrasi di YouTube, diserahkan melalui Kulon |

## 1. Tujuan dan Batasan Proyek

Proyek Tahap 2 merupakan pengembangan aplikasi desktop dari Tahap 1, bukan pembuatan aplikasi baru. Sebelum menambahkan fitur, setiap kelompok wajib menyempurnakan aplikasi Tahap 1 berdasarkan masukan diskusi kelas. Arah akhirnya adalah sebuah tool process mining yang bersifat general-purpose: fitur umumnya dapat digunakan pada berkas event log XES yang sesuai, tidak dibatasi pada BPIC17 atau Sepsis.

Berdasarkan Exercise 11.10 buku *Fundamentals of Business Process Management* (Dumas dkk.), aplikasi harus dapat menghasilkan model proses dari Sepsis Log menggunakan dua algoritma, yaitu Alpha Miner dan Inductive Miner. Untuk model yang sedang diproses, aplikasi menampilkan hasil pemeriksaan correctness (soundness) dan empat dimensi kualitas (fitness, precision, generalization, simplicity).

Mahasiswa tidak perlu membuat ulang algoritma discovery maupun rumus evaluasi metrik. Seluruh discovery, pemeriksaan soundness, dan pengukuran kualitas model wajib dilakukan dengan memanggil fungsi yang tersedia dalam PM4Py melalui aplikasi desktop.

## 2. Prasyarat: Revisi Tahap 1 dan Desain General-Purpose

- Revisi aplikasi Tahap 1 sesuai masukan diskusi kelas; sertakan catatan ringkas berisi masukan, perubahan, dan bukti uji ulang.
- Pertahankan fungsi Tahap 1 pada BPIC17, tetapi jadikan impor XES, penyiapan event log, analisis, dan penyajian hasil sebagai komponen yang dapat digunakan ulang.
- Jangan menggunakan nilai hasil, nama berkas, atau nama aktivitas yang ditanam langsung (hard-coded) untuk menghasilkan keluaran fitur umum. Semua hasil dihitung dari data yang dimuat lewat GUI.
- Gunakan satu aplikasi desktop terintegrasi. Source code dan logika PM4Py tidak boleh hanya tersedia sebagai skrip terpisah yang tidak dapat dipanggil dari GUI.

## 3. Dataset dan Protokol Eksperimen

Dataset wajib: **Sepsis Cases — Event Log (4TU.ResearchData)**: https://data.4tu.nl/articles/dataset/Sepsis_Cases_-_Event_Log/12707639. Tautan yang tercantum dalam Exercise 11.10: http://tinyurl.com/SepsisLog. Berkas `.xes.gz` boleh didekompresi sebelum diimpor.

1. Muat Sepsis Log melalui pemilih berkas XES di aplikasi. Tampilkan jumlah case, event, aktivitas, dan atribut utama. Pastikan pemetaan case ID, activity, dan timestamp benar.
2. Gunakan event log yang sama, urutan event yang konsisten, dan preprocessing yang sama untuk kedua algoritma. Baseline: Alpha Miner dengan pengaturan default dan Inductive Miner dengan `noise_threshold = 0.0`.
3. Utamakan seluruh Sepsis Log. Jika satu eksperimen tidak dapat diselesaikan, laporkan kendalanya; subset berbasis case boleh dipakai sebagai eksperimen pengganti dengan label jelas, dan harus identik pada kedua algoritma.
4. Catat jumlah case/event yang dievaluasi, parameter, versi PM4Py, serta waktu discovery untuk setiap eksekusi (tidak termasuk impor dan render).

## 4. Fitur Wajib dalam Aplikasi

| Kode / Fitur | Ketentuan Minimum |
|---|---|
| **F08 · Impor dan status log** | Pilih file XES dari GUI; tampilkan ringkasan event log, atribut kunci, serta pesan kesalahan bila berkas tidak valid. |
| **F09 · Process discovery** | Jalankan Alpha Miner dan Inductive Miner lewat GUI pada log yang sama; hasilkan Petri net, initial marking, dan final marking melalui PM4Py. |
| **F10 · Visualisasi Petri net** | Tampilkan masing-masing model dalam aplikasi dengan place, transition, arc, dan marking yang terbaca; sediakan zoom/fit dan ekspor gambar minimal PNG atau SVG. |
| **F11 · Correctness** | Periksa soundness setiap model dengan PM4Py; tampilkan Sound, Not Sound, atau N/A beserta alasan/diagnostik bila tersedia. |
| **F12 · Kualitas model** | Hitung fitness, precision, generalization, dan simplicity pada setiap model menggunakan fungsi evaluasi bawaan PM4Py dengan parameter default. |

Fitur F08–F12 wajib dapat dijalankan dari GUI. Proses discovery dan evaluasi dilakukan untuk satu model pada satu waktu; aplikasi tidak diwajibkan memiliki tabel atau fitur perbandingan model. Saat terjadi kegagalan, tampilkan pesan informatif dan jangan gunakan hasil data sebelumnya seolah-olah hasil baru.

## 5. Pengukuran Metrik Menggunakan PM4Py

| Dimensi | Fungsi PM4Py dan Hasil yang Ditampilkan |
|---|---|
| **Correctness · Soundness** | `pm4py.check_soundness(net, im, fm)`. Tampilkan status Sound/Not Sound atau N/A jika pemeriksaan gagal. |
| **Fitness** | `pm4py.fitness_token_based_replay(log, net, im, fm)`. Tampilkan nilai `log_fitness` sebagai fitness model. |
| **Precision** | `pm4py.precision_token_based_replay(log, net, im, fm)`. Tampilkan nilai precision yang dihasilkan. |
| **Generalization** | `pm4py.generalization_tbr(log, net, im, fm)`. Tampilkan nilai generalization yang dihasilkan. |
| **Simplicity** | `pm4py.simplicity_petri_net(net, im, fm)`. Tampilkan nilai simplicity dengan parameter bawaan. |

**Ketentuan pengukuran.** Mahasiswa cukup memanggil fungsi evaluasi PM4Py dengan parameter default; tidak perlu mengimplementasikan rumus, mengembangkan algoritma pengukuran sendiri, atau melakukan tuning parameter. Gunakan fungsi pengukuran yang konsisten untuk setiap model yang dievaluasi. Catat versi PM4Py yang digunakan.

Semua nilai harus berasal dari pemrosesan PM4Py atas log dan model terkait. Apabila suatu metrik gagal dihitung, tampilkan N/A dan penyebabnya—jangan mengganti kegagalan dengan nilai 0. Mahasiswa wajib menjelaskan makna hasil soundness serta keempat metrik kualitas untuk model yang dievaluasi.

**Catatan teknis:** pada beberapa versi PM4Py, hasil `check_soundness` berisi pasangan status Boolean dan diagnostik. Pastikan status ditampilkan dengan benar, bukan membaca tuple sebagai nilai True.

## 6. Demonstrasi, Pengumpulan, dan Luaran

**Pengumpulan:** URL video YouTube melalui Kulon (Public atau Unlisted, bukan Private), dapat dibuka dosen tanpa izin tambahan. Deskripsi video wajib memuat nama lengkap dan NIM seluruh anggota serta URL repositori aplikasi (misalnya GitHub) berisi source code dan petunjuk menjalankan aplikasi. Repositori harus dapat diakses dosen.

**Ketentuan presentasi on camera.** Seluruh anggota kelompok wajib memperlihatkan wajah dengan jelas dalam video dan mengenakan pakaian yang rapi serta sopan. Setiap anggota wajib tampil saat menyampaikan bagiannya, termasuk jika demonstrasi aplikasi menggunakan rekaman layar.

Video wajib merupakan rekaman penggunaan aplikasi yang berjalan, bukan kumpulan tangkapan layar atau slide.

**Urutan demonstrasi yang harus terlihat:**

1. Tunjukkan perbaikan utama Tahap 1 berdasarkan masukan kelas; secara ringkas perlihatkan bahwa fitur sebelumnya masih berfungsi.
2. Impor Sepsis Log melalui GUI dan tunjukkan ringkasan data serta konfigurasi yang digunakan.
3. Jalankan Alpha Miner dan Inductive Miner secara bergantian; tampilkan Petri net dan marking dari hasil masing-masing.
4. Jalankan pemeriksaan soundness dan keempat metrik untuk setiap model.
5. Jelaskan hasil soundness, fitness, precision, generalization, dan simplicity dari tiap model yang ditampilkan. Perbandingan antarmodel, bila diperlukan, dapat dilakukan di luar aplikasi.

Selain video, setiap kelompok wajib menyiapkan source code terintegrasi, daftar dependency, catatan revisi Tahap 1, konfigurasi eksperimen, hasil metrik per model, dan dokumentasi teknis untuk pemeriksaan jika diminta dosen. Berkas-berkas tersebut tidak perlu diunggah ke Kulon kecuali ada instruksi tambahan. Batas waktu mengikuti penugasan Kulon.

## 7. Rubrik Penilaian

| Komponen | Bobot |
|---|---:|
| Revisi Tahap 1 dan integrasi aplikasi general-purpose | 10% |
| Implementasi Alpha Miner dan Inductive Miner | 25% |
| Visualisasi Petri net dan marking | 15% |
| Pemeriksaan soundness | 10% |
| Empat dimensi kualitas model dan interpretasi hasil | 20% |
| Demonstrasi Exercise 11.10, pengujian dan dokumentasi | 20% |
| **TOTAL** | **100%** |

**Referensi:** Dumas dkk., *Fundamentals of Business Process Management*, Exercise 11.10; Sepsis Cases — Event Log (4TU.ResearchData); dokumentasi PM4Py: https://processintelligence.solutions/pm4py/api/

---

*Catatan konversi: Isi substantif dari PDF 3 halaman dipertahankan. Header/footer berulang serta pemenggalan baris akibat tata letak PDF dihilangkan; tabel, urutan bagian, nomor fitur, formula API, dan ketentuan pengumpulan dipertahankan.*
