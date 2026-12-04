# BPIC17 Process Mining

Aplikasi desktop untuk proyek kelompok Data Mining yang kini mencakup **Tahap 1 dan Tahap 2**. Aplikasi membaca riwayat proses pengajuan pinjaman dari dataset **BPI Challenge 2017 (BPIC17)**, menjawab delapan butir latihan Tahap 1, dan menemukan model proses dengan Alpha Miner, Heuristic Miner, serta Inductive Miner. Setiap hasil dihitung dari file XES yang dipilih. Case Explorer menampilkan trace asli beserta event yang menjadi bukti, dan hasil latihan dapat diekspor ke CSV.

Dalam aplikasi ini, **case** adalah satu pengajuan pinjaman, **event** adalah satu kejadian pada pengajuan tersebut, dan **trace** adalah seluruh event pada satu case sesuai urutan aslinya. PM4Py membaca XES dan PySide6 menyediakan antarmuka desktop.

[![Hasil Exercise 11.7 A–E pada dataset BPIC17](docs/screenshots/03_exercise_117.png)](docs/screenshots/03_exercise_117.png)

[Persiapan Windows](#persiapan-di-windows) · [Demo langsung](#demo-langsung) · [Pengujian](#pengujian) · [Laporan dan screenshot](docs/test_report.md)

## Persiapan di Windows

### 1. Siapkan aplikasi

Pasang Git dan Python 3.13, lalu jalankan perintah berikut di PowerShell. Jika repositori sudah dikloning, buka foldernya dan mulai dari pembuatan virtual environment.

```powershell
git clone https://github.com/hanifihsann/BPIC17_Process_Mining.git
Set-Location .\BPIC17_Process_Mining
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Versi yang dipakai saat audit adalah Python 3.13, PySide6 6.11.3, PM4Py 2.7.23.13, dan pandas 2.3.3. Versi yang terpasang bisa diperiksa melalui **Bantuan → About**.

### 2. Siapkan dataset

Gunakan XES yang ditetapkan dosen atau unduh **BPI Challenge 2017 versi 1**, event log pengajuan pinjaman yang diterbitkan Boudewijn van Dongen (2017) dengan DOI `10.4121/uuid:5f3067df-f10b-45da-b98b-86ae4c7a310b`. Dataset disimpan lokal. [Rekaman dataset 4TU](https://data.4tu.nl/articles/_/12696884/1) · [Unduh arsip XES](https://data.4tu.nl/file/34c3f44b-3101-4ea9-8281-e38905c68b8d/f3aec4f7-d52c-4217-82f4-57d719a8298c)

Jika sudah memiliki file `.xes`, gunakan file tersebut langsung. Untuk arsip `BPI Challenge 2017.xes.gz`, buat folder `data` dengan perintah berikut.

```powershell
New-Item -ItemType Directory -Force .\data | Out-Null
```

Simpan arsip unduhan di `data`, lalu jalankan perintah ekstraksi di bawah. Lewati langkah ini jika file hasil sudah tersedia.

```powershell
@'
import gzip
from pathlib import Path
from shutil import copyfileobj

folder = Path("data")
with gzip.open(folder / "BPI Challenge 2017.xes.gz", "rb") as archive:
    with (folder / "BPI Challenge 2017.xes").open("xb") as xes:
        copyfileobj(archive, xes)
'@ | .\.venv\Scripts\python.exe -
```

### 3. Buka aplikasi

```powershell
.\.venv\Scripts\python.exe main.py
```

## Demo langsung

Sebelum presentasi, ekstrak dataset dan siapkan folder tujuan untuk menyimpan CSV. Angka berikut adalah hasil verifikasi pada **BPIC17 versi 1**. File XES lain akan menghasilkan angka sesuai isinya.

| Langkah | Aksi di aplikasi | Yang ditunjukkan |
|---|---|---|
| 1. Impor dan validasi | **Import Dataset → Pilih file XES**, lalu pilih `BPI Challenge 2017.xes`. Tunggu status **siap digunakan**. | Dataset aktif, atribut yang tersedia, **31.509 case** dan **1.202.267 event**. |
| 2. Overview | Klik **Buka Overview** setelah impor. Pilih **Frekuensi aktivitas** untuk melihat distribusi event atau **Durasi per case** untuk mencari berdasarkan Case ID. | Rentang waktu, frekuensi aktivitas, dan rata-rata durasi **21,8996 hari**. Durasi dihitung dari timestamp event terakhir dikurangi event pertama pada trace asli. |
| 3. Exercise 11.7 | Buka **Exercise 11.7 → Jalankan Analisis 11.7**. Lihat tab **Ringkasan A–E** dan **Case terpilih**. | A dan B merangkum jumlah case dan durasi. C memilih trace yang memuat `O_Accepted`, D memilih trace yang memuat `O_Refused`, dan E memilih trace yang berakhir dengan `O_Cancelled`. |
| 4. Exercise 11.15 dan 11.18 | Buka **Exercise 11.15 & 11.18 → Jalankan Analisis**. Pindah antara kedua tab hasil. | **13 case** memiliki minimal dua event fraud berstatus `complete`. Di antaranya, **3 case** memiliki minimal dua event tersebut oleh resource yang sama. |
| 5. Exercise 11.22 | Buka **Exercise 11.22 → Jalankan Analisis**. | **902 dari 31.509 case (2,862674%)** memiliki `O_Cancelled` sebelum `O_Accepted` dalam trace yang sama. Event lain boleh berada di antaranya. |
| 6. Bukti event | Pada hasil 11.22, klik dua kali baris `Application_428409768`. Gunakan pemilih bukti di **Case Explorer** untuk melompat ke event yang disorot. | Trace lengkap berisi 45 event. `O_Cancelled` ada di urutan **#19** dan `O_Accepted` di **#43**. Untuk bukti 11.18, buka `Application_1221917431` dari tab 11.18 dan tunjukkan event **#60** dan **#74**, keduanya oleh `User_144`. |
| 7. Ekspor | Buka **Export Results → Ekspor Ringkasan ke CSV…**. Lalu pilih kategori **11.22** dan klik **Ekspor Daftar Case ke CSV…**. | Buka kedua file. Ringkasan berisi **8 baris jawaban** setelah ketiga menu latihan dijalankan. Daftar 11.22 berisi **902 baris case** beserta posisi dan timestamp bukti. |
| 8. Reset dan jalankan ulang | Kembali ke **Exercise 11.22**, klik **Reset hasil**, lalu **Jalankan ulang**. | Hasil muncul kembali dari dataset aktif yang sama dan jumlahnya tetap 902 case. |

Case Explorer menampilkan nomor urut mulai dari **1**, sedangkan kolom **Posisi Evidence (0-based)** di CSV dimulai dari **0**. Jika tombol ekspor belum aktif, jalankan latihan yang sesuai dengan kategori yang dipilih. Impor file baru yang berhasil mengosongkan hasil sebelumnya.

## Tahap 2 — Process Discovery

1. Impor file XES, lalu buka **Process Discovery**. Ketiga miner memakai urutan event yang sama dari dataset aktif.
2. Pilih **Cakupan event**. **Otomatis** memakai event berstatus `complete` bila setidaknya satu event lengkap tersedia, lalu mengabaikan trace yang menjadi kosong. **Hanya lifecycle complete** mensyaratkan event `complete`. **Semua event** memakai seluruh lifecycle.
3. Atur **Heuristics · dependency** (awal `0,50`) dan **Inductive · noise** (awal `0,00`) bila diperlukan, lalu klik **Jalankan 3 Miner**. Progress menunjukkan miner yang sedang berjalan.
4. Buka **Bandingkan** untuk melihat jumlah place, transisi berlabel dan tak terlihat, arc, serta waktu tiap miner. Pilih tab miner untuk membuka Petri net. Lingkaran adalah place, kotak adalah aktivitas, dan `τ` adalah transisi tak terlihat. Label **Awal** dan **Akhir** menunjukkan marking dan jumlah token.
5. Gunakan **Pas layar** untuk menampilkan seluruh diagram, **Fokus aktivitas** untuk melompat ke aktivitas yang dipilih, atau **Jendela besar** untuk presentasi. Seret diagram untuk bergeser dan gunakan **Ctrl + roda mouse** untuk zoom. **Simpan PNG** menyimpan seluruh diagram. **Jalankan ulang** memakai pengaturan eksekusi terakhir. Gunakan **Jalankan 3 Miner** untuk menerapkan pengaturan yang baru dipilih.

6. Tabel **Bandingkan** dan setiap tab miner menampilkan pemeriksaan **Soundness** serta **Fitness, Precision, Generalization, dan Simplicity** dari fungsi evaluasi bawaan PM4Py. Nilai yang gagal dihitung ditampilkan sebagai `N/A`, bukan nol. Ringkasan juga mencatat versi PM4Py dan waktu discovery tiap miner.

Alpha Miner membentuk model dari relasi langsung antaraktivitas. Heuristics Miner mempertimbangkan frekuensi dan kekuatan relasi. Inductive Miner memecah perilaku menjadi pola seperti urutan, pilihan, paralel, dan loop. [Dokumentasi API discovery PM4Py](https://processintelligence.solutions/app/pm4py/api/api/pm4py.discovery.html)

Protokol baseline Sepsis dan pemetaan fungsi evaluasi tersedia di [dokumentasi Tahap 2](docs/tahap2.md).

Pada BPIC17 versi 1, cakupan **Otomatis** menggunakan **475.306 dari 1.202.267 event**, **31.509 case**, dan **24 aktivitas**. Dengan ambang awal, hasilnya sebagai berikut.

| Miner | Place | Transisi berlabel | Transisi τ | Arc |
|---|---:|---:|---:|---:|
| Alpha | 25 | 24 | 0 | 87 |
| Heuristics | 49 | 24 | 70 | 220 |
| Inductive | 34 | 24 | 29 | 114 |

Hasil lengkap 11.7 A–E, perbandingan dengan materi, dan contoh bukti ada di laporan. Mean 11.7 D dan E dikonfirmasi dengan hitung ulang langsung dari timestamp XES karena angkanya berbeda dari slide. [Laporan audit dan screenshot bukti](docs/test_report.md)

## Pengujian

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m tests.verify_bpic17 ".\data\BPI Challenge 2017.xes"
```

Audit mencatat **81 tes lulus**, termasuk alur Process Discovery, pilihan lifecycle, reset, dan ekspor PNG. Perintah kedua menjalankan alur GUI Tahap 1 pada BPIC17 asli, memeriksa delapan jawaban serta evidence, membaca kembali CSV, dan mengulang analisis. Sesuaikan path XES bila file disimpan di folder lain. Untuk menyimpan screenshot, tambahkan `--screenshots .\data\screenshots`. [Matriks pengujian Tahap 1](docs/test_matrix.md)

## Struktur dan kontribusi

| Penanggung jawab | Bagian |
|---|---|
| Anggota 1 | Impor, validasi, dan overview di `modules/data_loader.py`, `modules/overview.py`, dan `gui/import_overview_page.py` |
| Anggota 2 | Exercise 11.7 A–E dan ekspor CSV di `modules/exercise_117.py`, `modules/export_csv.py`, dan panel terkait |
| Anggota 3 | Exercise 11.15/11.18 di `modules/exercise_115_118.py` dan panel terkait |
| Anggota 4 | Exercise 11.22, Case Explorer, dan matriks pengujian di `modules/exercise_1122.py`, `modules/case_explorer.py`, dan panel terkait |
| Anggota 5 | Integrasi desktop di `main.py`, `gui/main_window.py`, `gui/app_state.py`, `gui/workers.py`, dan `gui/widgets/` |

Panel berbagi satu log aktif melalui `AppState`. Impor, pengindeksan Case Explorer, analisis, dan ekspor berjalan di worker agar navigasi tetap bisa digunakan selama pemrosesan.
