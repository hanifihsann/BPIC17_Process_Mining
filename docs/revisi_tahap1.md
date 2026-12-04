# Catatan revisi Tahap 1

Instruksi Tahap 2 meminta kelompok menindaklanjuti masukan diskusi kelas. Workspace yang diperiksa memuat instruksi dan laporan Tahap 1, tetapi belum memuat catatan masukan kelas yang dapat dikutip. Tabel ini mencatat temuan audit dan permintaan UI/UX yang bisa ditelusuri.

| Asal | Temuan | Revisi dan file | Bukti uji ulang |
|---|---|---|---|
| Kompatibilitas impor | Dialog dan loader sebelumnya hanya menerima `.xes`. | `modules/data_loader.py` dan `gui/import_overview_page.py` menerima `.xes.gz` melalui PM4Py dan menampilkan jumlah aktivitas unik. | Unit test membaca fixture arsip gzip. Sepsis dan BPIC17 asli dimuat lewat pemilih berkas GUI. |
| Audit fungsional | Log umum dapat dibuka, tetapi preset BPIC17 bisa menghasilkan angka nol pada log tanpa aktivitas yang disyaratkan. | `gui/main_window.py`, `main.py`, dan `gui/pages/exercise_117_page.py` memeriksa aktivitas dari ringkasan log aktif. Preset yang tidak cocok memberikan alasan dan menonaktifkan aksi jalankan. | Tiga preset dinonaktifkan pada Sepsis. Preset BPIC17 menjalankan delapan jawaban seperti baseline. |
| Audit usability | Informasi impor, sesi analisis, dan preset masih bercampur di navigasi datar. | `gui/pages/dashboard_page.py`, `gui/main_window.py`, serta `gui/styles.py` menyediakan Dashboard, navigasi berkelompok, pintasan proses, dan konteks dataset yang terlihat saat berpindah halaman. | Alur Windows menavigasi menu lewat tombol dan keyboard. Case Explorer membuka trace dari BPIC17 dan Sepsis. |
| Penyajian data | Overview dan perpindahan menuju discovery memerlukan langkah tambahan. | `gui/import_overview_page.py` menampilkan jumlah aktivitas, distribusi, durasi, dan aksi langsung menuju Process Discovery. | Dari GUI Sepsis, Overview menunjukkan 1.050 case, 15.214 event, dan 16 aktivitas. |

## Regresi BPIC17

Verifikasi melalui GUI pada file `cases/BPI Challenge 2017.xes` memuat **31.509 case dan 1.202.267 event**. Query 11.7 C/D/E menghasilkan **17.228 / 3.720 / 4.436** case. Query 11.15 dan 11.18 menghasilkan **13 / 3** case. Query 11.22 menemukan **902 case** (**2,862674%**). Rata-rata durasi B/C/D/E, posisi event bukti, dan delapan baris ringkasan cocok dengan audit Tahap 1.

Ekspor daftar case menghasilkan **25.384** baris gabungan 11.7 C/D/E, **13** baris 11.15, **3** baris 11.18, dan **902** baris 11.22. Reset dan re-run mengembalikan angka yang sama. Uji integrasi juga memeriksa kegagalan impor dan penghapusan hasil sebelumnya setelah berhasil mengganti dataset. [Laporan Tahap 1](test_report.md)

```powershell
.\.venv\Scripts\python.exe -m tests.verify_bpic17 ".\cases\BPI Challenge 2017.xes"
```

## Pelengkapan catatan masukan kelas

Anggota 1 mencocokkan catatan diskusi kelompok dengan revisi sebelum pemeriksaan akhir. Untuk setiap masukan, catat saran yang diterima, perubahan terkait beserta file atau commit-nya, dan langkah serta hasil uji ulang. [Pembagian tugas Tahap 2](pembagian_tahap2.md)
