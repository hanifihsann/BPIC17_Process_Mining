# Perubahan audit teknis

Audit dimulai dari `69c826e` pada cabang lokal `audit/technical-academic`. Algoritma, API evaluasi default PM4Py dan definisi kasus BPIC17 tetap mengikuti instruksi.

| Perubahan | Bukti regresi |
|---|---|
| Soundness menyimpan outcome `SOUND`, `NOT_SOUND`, `TIMEOUT`, atau `ERROR`. Halaman menampilkan status belum dievaluasi sebelum pemeriksaan. Jalur beberapa miner juga menggunakan batas soundness. | `test_soundness_error_distinct_from_not_sound` dan `test_timeout_reaps_process_and_csv_distinguishes_timeout`. Sweep memuat timeout serta putusan positif dan negatif. |
| Model Quality, Inspector dan status global membedakan evaluasi penuh, parsial dan gagal. CSV menambahkan kolom `Outcome` dan mempertahankan `Status`, nilai dan diagnostik. Kartu precision menerangkan batas interpretasi. | `tests.verify_sepsis` memeriksa teks kartu, status hasil, dan `Outcome` dalam CSV model aktif. |
| Importir dipatok ke PM4Py `iterparse` dengan urutan asal. Pemindaian XML khusus penghitung progress terminal dimatikan. Tahap impor dan hitung overview tetap berjalan di worker dan statusnya tampil di GUI. | BPIC17 asli, regresi impor rusak dan gzip, fixture dengan timestamp sama dan atribut tambahan. |
| Atribut aktivitas XES harus teks. Nilai waktu nonteks yang bukan objek tanggal ditolak agar angka tidak terbaca sebagai timestamp epoch. | `test_xes_bad_types_empty_and_malformed`. |
| Ringkasan 11.7 dan CSV menampilkan `N/A` jika kategori tidak memiliki durasi valid. Nilai durasi 0 hari tetap tampil untuk case dengan timestamp sama. Payload numerik lama tetap tersedia untuk pemanggil yang memakai `valid_duration_cases`. | `test_117_empty_group_is_distinguished_from_zero_day_mean`. Seluruh jawaban BPIC17 asli dicek ulang. |
| Petunjuk instalasi memperbarui pip di virtual environment. Audit memperbarui pip lokal dari 25.1.1 ke 26.3.1. | Pemindaian advisori sebelum dan sesudah serta `pip check`. Versi library aplikasi dipertahankan. |
| Verifikasi independen, eksperimen GUI lima threshold, komparator CSV, dan fixture proses umum ditambahkan. | [Verifikasi independen](INDEPENDENT_VERIFICATION.md), [laporan tes](TEST_REPORT.md), [hasil CSV](MODEL_QUALITY_COMPARISON.csv). |
