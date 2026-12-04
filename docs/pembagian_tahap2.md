# Pembagian tugas kelompok Tahap 2

Pembagian lima anggota mencakup verifikasi revisi Tahap 1, eksperimen Exercise 11.10, dan pemeriksaan hasil. Tanggung jawab pengembangan Tahap 1 tercatat di [README](../README.md#kontribusi-pengembangan-tahap-1).

| Anggota | Tanggung jawab | Luaran yang disiapkan |
|---|---|---|
| 1 | Verifikasi revisi Tahap 1. Jalankan 11.22 pada BPIC17 dan periksa jejak event di Case Explorer. | Catatan masukan, perubahan, dan uji ulang. Bukti `O_Cancelled` di #19 mendahului `O_Accepted` di #43 pada `Application_428409768`. [Catatan revisi](revisi_tahap1.md) |
| 2 | Impor Sepsis melalui GUI, verifikasi pemetaan Case ID, aktivitas, dan timestamp, lalu siapkan log untuk kedua miner. | Ringkasan **1.050 case, 15.214 event, 16 aktivitas**. Konfigurasi **Semua event**, **Log lengkap**, Alpha default, Inductive `noise_threshold=0.0`, dan PM4Py 2.7.23.13. [Protokol eksperimen](tahap2.md#dataset-dan-protokol) |
| 3 | Jalankan Alpha Miner, periksa Petri net beserta marking awal dan akhir, lalu evaluasi model. | Gambar Petri net serta CSV yang memuat konfigurasi, status soundness, dan empat metrik Alpha. [Hasil log lengkap](tahap2.md#log-lengkap) |
| 4 | Jalankan Inductive Miner dengan konfigurasi log yang sama, periksa Petri net dan kedua marking, lalu evaluasi model. | Gambar Petri net serta CSV hasil Inductive. Catat penyebab `N/A` jika pemeriksaan soundness mencapai batas waktu. [Hasil log lengkap](tahap2.md#log-lengkap) |
| 5 | Interpretasikan soundness dan empat metrik dari kedua model. Periksa kelengkapan dan konsistensi hasil. | Interpretasi berdasarkan layar **Model Quality** dan CSV untuk setiap cakupan log. [Interpretasi](tahap2.md#interpretasi) · [Luaran teknis](luaran_teknis_tahap2.md) |

Anggota 2 menyamakan konfigurasi log untuk Anggota 3 dan 4. Keduanya mencatat metadata dari **Inspector** dan menyimpan hasil evaluasi sebelum mengganti model atau pengaturan. Anggota 5 mencocokkan laporan dengan konfigurasi dan CSV kedua model.
