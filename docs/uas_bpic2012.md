# Praktik UAS · BPI Challenge 2012

Panduan ini memakai `cases/BPI_Challenge_2012.xes`. Log asli berisi 13.087 case, 262.200 event, 24 aktivitas unik, dan 4.366 varian. Satu varian adalah satu urutan lengkap nama aktivitas dalam trace. Angka di bawah dihitung dari file tersebut.

## A · Filtering dan bukti hasil

1. Impor log asli dari **Event log → Import Dataset**. Buka **Event log → Filter**, pilih preset `A.1` sampai `A.7`, lalu klik **Terapkan filter**. Memilih preset mengganti aturan sebelumnya. Setiap preset diterapkan pada file sumber yang sedang diimpor.
2. Pada setiap hasil, tunjukkan **Cakupan kerja** untuk jumlah case, event, aktivitas unik, dan varian. Buka **Case terpilih** untuk melihat Case ID dan klik dua kali pada baris untuk melihat event hasil filter di **Case Explorer**. Tab **Bukti jawaban** menampilkan nama aktivitas yang hilang atau Case ID yang mendukung jawaban.
3. Setelah A.1, klik **Ekspor XES aktif** dan simpan dengan nama `BPIC2012_A.xes`. Untuk A.5, impor file tersebut agar preset A.5 muncul. Impor ulang log asli sebelum A.6 dan A.7. Gunakan nama lain jika mengekspor hasil dari preset berikutnya.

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

Impor ulang `BPIC2012_A.xes` melalui **Import Dataset**. Buka **Analisis proses → Bandingkan model → Temukan 3 model**. Pilih setiap miner di tab **Petri net** untuk menunjukkan marking awal dan akhir. Klik **Sorot A_APPROVED, A_REGISTERED, dan A_ACTIVATED**, lalu buka **Struktur dan relasi** untuk melihat hasil pemeriksaan pada marking yang dapat dicapai.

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
| 2 | A.4–A.5 dan model Alpha pada B | Tunjukkan tiga Case ID tanpa `O_ACCEPTED`, impor sublog untuk A.5, lalu buktikan hitungan `A_PREACCEPTED`. Pada B, jelaskan struktur dan relasi di Petri net Alpha. |
| 3 | A.6 dan model Heuristics pada B | Impor kembali log asli. Jelaskan tanggal mulai dalam zona waktu asli dan buka contoh case dengan event Desember. Pada B, jelaskan marking, struktur, dan relasi pada model Heuristics. |
| 4 | A.7 dan model Inductive pada B | Jelaskan lima varian teratas dan persentase penolakan. Impor ulang `BPIC2012_A.xes`, jalankan **Temukan 3 model**, lalu jelaskan model Inductive dan rangkum perbandingan struktur ketiga model. |
| 5 | Seluruh C | Jalankan evaluasi model yang dibuat pada B, tampilkan tabel kualitas, lalu jelaskan trade-off dan pilihan model terbaik. |

Selesaikan A.1–A.7 berurutan. Setelah anggota 4 menyiapkan tiga model pada awal B, anggota 2 menunjukkan Alpha, anggota 3 menunjukkan Heuristics, dan anggota 4 menutup dengan Inductive serta perbandingan struktur. Anggota 5 melanjutkan dari hasil discovery tersebut untuk C.

## Pengujian ulang

```powershell
.\.venv\Scripts\python.exe -m tests.verify_bpic2012 cases/BPI_Challenge_2012.xes
```

Pengujian mengimpor BPIC2012, memeriksa tujuh hasil terhadap hitungan XML independen, menyimpan dan memuat kembali sublog A.1, lalu menjalankan discovery serta evaluasi dari antarmuka aplikasi. Gunakan `--output` dengan direktori baru untuk menyimpan hasil ekspor pengujian.
