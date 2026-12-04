# Panduan video Exercise 11.10

Jalankan `main.py` dari repository. Siapkan kedua XES di folder `cases` dan folder tujuan untuk PNG/CSV. Waktu evaluasi bergantung pada mesin. Pada pengujian, soundness Inductive pada log lengkap mencapai batas 60 detik dan penghitungan metrik lainnya dilanjutkan.

| Urutan | Tindakan yang direkam | Narasi singkat |
|---:|---|---|
| 1 | Buka aplikasi dan impor BPI Challenge 2017. Jalankan **Exercise 11.22** dan buka sebuah case hasil dari tabel. | “Tahap 1 tetap berjalan. Dari 31.509 pengajuan, 902 case memiliki event pembatalan sebelum penerimaan, dan posisi kedua event bisa diperiksa di trace asli.” |
| 2 | Impor `Sepsis Cases - Event Log.xes`. Buka **Overview**. | “Sekarang satu case mewakili jalur penanganan pasien. Log ini punya 1.050 case, 15.214 event, dan 16 aktivitas. Aplikasi mengenali Case ID, aktivitas, dan timestamp dari atribut XES.” |
| 3 | Klik **Buka Process Discovery**. Pilih **Alpha Miner**. Biarkan **Semua event**, **Log lengkap**, dan parameter default. Klik **Jalankan discovery**. | “Model dibuat dari semua event dalam urutan trace. Waktu discovery dihitung terpisah dari impor, penataan diagram, dan evaluasi.” |
| 4 | Tunjukkan place, aktivitas, arc, dan label **Awal/Akhir**. Coba **Pas layar**, fokus satu aktivitas, dan **Ekspor** dalam format PNG atau SVG. Buka **Inspector** untuk melihat detail eksperimen. | “Token awal dan akhir menunjukkan kondisi awal dan akhir proses. Panah menunjukkan arah hubungan antarelemen Petri net.” |
| 5 | Klik **Evaluasi model** dan buka diagnostik Alpha. Tunjukkan empat kartu dan ekspor CSV bila diperlukan. | “Pada log lengkap, Alpha diberi status Not Sound oleh PM4Py. Fitness menilai replay, precision menilai keleluasaan perilaku tambahan, generalization meringkas dukungan replay, dan simplicity menilai struktur arc.” |
| 6 | Kembali ke **Process Discovery**, pilih **Inductive Miner**, pertahankan log yang sama, dan pastikan **Noise threshold** `0,00`. Jalankan discovery, perlihatkan Petri net termasuk `τ`, lalu klik **Evaluasi model**. | “Inductive memecah perilaku menjadi pola proses. Simbol tau adalah transisi internal. Model bisa dibuka sembari pemeriksaan kualitas berjalan.” |
| 7 | Tunjukkan hasil PM4Py Inductive. Bila status soundness **N/A**, baca alasan. Jika mendemonstrasikan subset, atur **Batas case** yang sama untuk Alpha dan Inductive, lalu perlihatkan label hasil. | “Pada percobaan log lengkap kami, PM4Py belum menyelesaikan soundness dalam batas waktu. Empat skor lain tetap tersedia. Status dari subset berlaku untuk model subset itu.” |
| 8 | Tutup dengan temuan dari hasil yang baru ditampilkan. | “Fitness yang lebih tinggi berarti replay log lebih baik. Precision yang lebih rendah menunjukkan model memberikan lebih banyak kemungkinan perilaku. Soundness menilai aspek yang berbeda dari keempat skor tersebut.” |

Sumber angka, konfigurasi, dan interpretasi lengkap tersedia di [laporan eksperimen](tahap2.md).

## Ketentuan pengumpulan

Semua anggota tampil dengan wajah jelas saat menyampaikan bagiannya dan mengenakan pakaian rapi serta sopan. Rekam aplikasi yang sedang digunakan. Pastikan video YouTube diatur ke **Public** atau **Unlisted** dan dapat dibuka oleh dosen. Masukkan nama lengkap serta NIM semua anggota dan URL repositori dalam deskripsi video. Serahkan URL video melalui Kulon sesuai penugasan. [Instruksi resmi Tahap 2](Instruksi_Proyek_Tahap_2_Sepsis_PM4Py.md)
