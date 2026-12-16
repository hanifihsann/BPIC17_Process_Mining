# Praktik UAS · BPI Challenge 2012

Panduan ini memakai `cases/BPI_Challenge_2012.xes`. Log asli berisi 13.087 case, 262.200 event, 24 aktivitas unik, dan 4.366 varian. Satu varian adalah satu urutan lengkap nama aktivitas dalam trace. Angka di bawah dihitung dari file tersebut.

## A · Filtering dan bukti hasil

1. Impor log asli dari **Event log → Import Dataset**. Buka **Event log → Filter**. Pilih jenis filter, isi nilai, klik **Tambah aturan** untuk setiap aturan, lalu klik **Terapkan filter**. Gunakan **Pulihkan log lengkap** sebelum memulai soal independen berikutnya.
2. Pada setiap hasil, buka **Cakupan kerja** untuk jumlah case, event, aktivitas unik, dan varian. Klik dua kali pada baris **Case terpilih** untuk membuka event hasil filter di **Case Explorer**. Di **Analisis hasil**, pilih analisis dan klik **Hitung pada log aktif**.
3. Setelah A.1, klik **Ekspor XES aktif** dan simpan dengan nama `BPIC2012_A.xes`. Impor berkas tersebut untuk A.5. Impor ulang log asli untuk A.6–A.7. Jika mengekspor hasil lain, gunakan nama berkas yang berbeda.

| Soal | Aturan di Filter | Analisis hasil |
|---|---|---|
| A.1 | **Prefix aktivitas (pilih event)** dengan nilai `A_` | **Case mengandung aktivitas** `A_CANCELLED` |
| A.2 | **Lifecycle transition (pilih event)** dengan nilai `COMPLETE` | **Aktivitas hilang dari log sumber** |
| A.3 | **Rentang numerik atribut case**, pilih `AMOUNT_REQ` dengan batas `10000` dan `20000` | **Case mengandung aktivitas** `A_APPROVED`. Baca persentase pada ringkasan. |
| A.4 | **Mengandung aktivitas** `A_APPROVED` | **Case tanpa aktivitas** `O_ACCEPTED`. Baca Case ID pada tabel. |
| A.5 | Pada sublog A.1, gabungkan **Dimulai dengan** `A_SUBMITTED` dan **Diakhiri dengan** `A_DECLINED` | **Case mengandung aktivitas** `A_PREACCEPTED` |
| A.6 | **Tanggal mulai case (zona waktu asli)**, dari 1 sampai 30 November 2011 | **Case punya event setelah tanggal (zona waktu asli)**, isi 30 November 2011. |
| A.7 | **Varian teratas** dengan jumlah `5` | **Case mengandung aktivitas** `A_DECLINED`. Buka **Peta dan varian → Varian** untuk melihat frekuensinya. |

| Soal | Case | Event | Aktivitas unik | Varian | Jawaban dan bukti |
|---|---:|---:|---:|---:|---|
| A.1 · Prefix `A_` | 13.087 | 60.849 | 10 | 17 | **2.807 case** mengandung `A_CANCELLED`. Simpan hasil sebagai `BPIC2012_A.xes`. |
| A.2 · `COMPLETE` | 13.087 | 164.506 | 23 | 4.336 | `W_Wijzigen contractgegevens` hilang dari hasil. |
| A.3 · `AMOUNT_REQ` 10.000–20.000 | 4.370 | 97.740 | 24 | 1.908 | **21,17%** atau **925 dari 4.370 case** mengandung `A_APPROVED`. Kolom **Atribut case** memperlihatkan nilai `AMOUNT_REQ`. |
| A.4 · Case mengandung `A_APPROVED` | 2.246 | 99.925 | 21 | 2.067 | **3 case** tanpa `O_ACCEPTED`. ID `177083`, `180310`, dan `198310`. |
| A.5 · Awal `A_SUBMITTED`, akhir `A_DECLINED` pada sublog A.1 | 7.635 | 26.454 | 6 | 4 | **1.916 case** mengandung `A_PREACCEPTED`. |
| A.6 · Case mulai November 2011 | 2.940 | 54.772 | 24 | 1.037 | **666 case** memiliki event setelah November 2011. Tanggal mengikuti zona waktu yang tertulis pada timestamp XES. |
| A.7 · Lima varian teratas | 5.941 | 26.897 | 6 | 5 | **100%** atau **5.941 dari 5.941 case** mengandung `A_DECLINED`. Frekuensi lima varian adalah 3.429, 1.872, 271, 209, dan 160 case. |

A.1 dan A.2 memilih event dan mengecualikan case yang kehilangan seluruh event. A.3–A.7 memilih case dengan mempertahankan trace utuh dari sumber yang berlaku untuk soal. Untuk A.6, aplikasi membaca kembali offset asli sebelum membandingkan tanggal event pertama dan tanggal event sesudah November. Tampilan Case Explorer pada hasil A.6 juga memakai timestamp ber-offset asli.

## B · Discovery dan struktur model

Impor ulang `BPIC2012_A.xes` melalui **Import Dataset**. Buka **Analisis proses → Bandingkan model → Temukan 3 model**. Di **Struktur dan relasi**, pilih `A_APPROVED`, `A_REGISTERED`, dan `A_ACTIVATED`, lalu klik **Analisis relasi dan sorot**. Buka setiap miner di tab **Petri net** untuk melihat aktivitas yang disorot serta marking awal dan akhir.

Ketiganya memakai **60.849 event dari 13.087 case**, dengan label `concept:name`. Pengujian memakai PM4Py 2.7.23.13 dalam konfigurasi lokal, Alpha default, Heuristics `dependency_threshold=0.5`, dan Inductive `noise_threshold=0.0` serta `multi_processing=False`.

| Struktur | Alpha Miner | Heuristics Miner | Inductive Miner |
|---|---:|---:|---:|
| Place | 12 | 12 | 13 |
| Visible transition | 10 | 10 | 10 |
| Silent transition | 0 | 8 | 6 |
| Arc | 41 | 39 | 36 |

Pada masing-masing model, aplikasi menemukan marking yang dapat mengaktifkan `A_APPROVED`, `A_REGISTERED`, dan `A_ACTIVATED` secara paralel, dengan token cukup untuk ketiga transisi. Pada diagram, perhatikan place yang menyediakan token untuk transisi yang disorot dan jalur τ di Heuristics serta Inductive.

## C · Kualitas model

Klik **Evaluasi 3 model** pada halaman yang sama. Aplikasi memakai model dari langkah B dan proyeksi log yang sama untuk setiap evaluasi. Tabel menampilkan soundness, empat metrik, dan keterangan PM4Py jika pemeriksaan gagal atau melewati batas waktu.

Pemeriksaan soundness pertama memiliki batas 60 detik per model. Jika muncul **N/A · Timeout**, klik **Ulangi soundness tanpa batas waktu** untuk memeriksa kembali model yang statusnya belum tersedia. **Hentikan pemeriksaan** membatalkan proses ulang. Kedua tindakan mempertahankan empat skor yang sudah dihitung.

| Parameter | Alpha Miner | Heuristics Miner | Inductive Miner |
|---|---:|---:|---:|
| Soundness | Not Sound | Not Sound | Sound |
| Fitness | 0,703310 | 0,889625 | 1,000000 |
| Precision | 1,000000 | 1,000000 | 0,634606 |
| Generalization | 0,984914 | 0,888047 | 0,976348 |
| Simplicity | 0,366667 | 0,625000 | 0,674419 |

**Inductive Miner adalah pilihan terbaik untuk sublog ini** jika prioritasnya kelayakan model dan kemampuan mereproduksi log. Model ini sound, fitness-nya tertinggi, simplicity-nya tertinggi menurut metrik PM4Py, dan generalization-nya mendekati Alpha. Trade-off utamanya adalah precision 0,634606. Alpha punya generalization tertinggi tetapi fitness dan simplicity terendah. Heuristics memperbaiki fitness dan simplicity dibanding Alpha, tetapi statusnya masih Not Sound. Precision 1,000000 pada Alpha dan Heuristics harus dibaca bersama fitness karena precision berbasis replay bergantung pada prefiks yang dapat direplay.

## Pembagian lima anggota

| Anggota | Bagian | Yang ditunjukkan saat praktik |
|---|---|---|
| 1 | A.1–A.3 | Impor BPIC2012 asli. Tunjukkan dua filter event dan satu filter numerik. Simpan `BPIC2012_A.xes`, lalu jelaskan jumlah pembatalan, aktivitas yang hilang, dan persentase persetujuan. |
| 2 | A.4–A.6 | Periksa Case ID tanpa `O_ACCEPTED`, hitung `A_PREACCEPTED` pada sublog A.1, lalu kembali ke log asli untuk analisis tanggal dan zona waktu. |
| 3 | A.7 dan model Alpha pada B | Periksa frekuensi lima varian dan persentase penolakan. Impor `BPIC2012_A.xes`, jalankan discovery ketiga miner, lalu jelaskan Petri net Alpha. |
| 4 | Model Heuristics dan Inductive pada B | Periksa marking dan relasi kedua Petri net. Bandingkan jumlah place, visible transition, silent transition, dan arc dari ketiga model. |
| 5 | Seluruh C | Jalankan evaluasi model yang dibuat pada B, tampilkan tabel kualitas, lalu jelaskan trade-off dan pilihan model terbaik. |

## Pengujian ulang

```powershell
.\.venv\Scripts\python.exe -m tests.verify_bpic2012 cases/BPI_Challenge_2012.xes
```

Pengujian menjalankan tujuh aturan dan analisis dari kontrol GUI umum, memeriksa hasil terhadap angka acuan, serta menyimpan dan memuat kembali sublog A.1. Pengujian juga memilih aktivitas sendiri untuk analisis relasi dan menjalankan evaluasi dari GUI. Gunakan `--output` dengan direktori baru untuk menyimpan hasil ekspor pengujian.
