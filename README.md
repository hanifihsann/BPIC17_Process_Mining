# Process Intelligence Studio

Aplikasi desktop **process mining general-purpose** berbasis Python, PySide6, dan PM4Py. Impor event log XES untuk melihat peta proses, menelusuri varian dan case, memfilter log, lalu membangun dan mengevaluasi Petri net dari cakupan yang dipilih.

- **Praktik UAS · BPI Challenge 2012** memakai tujuh skenario filter umum, ekspor `BPIC2012_A.xes`, dan perbandingan Alpha, Heuristics, dan Inductive Miner.
- **Tahap 1 · BPI Challenge 2017** mencakup latihan 11.7 A–E, 11.15, 11.18, dan 11.22 dengan bukti event dan ekspor CSV.
- **Tahap 2 · Sepsis Cases Event Log** mereproduksi Exercise 11.10 dengan discovery Petri net, pemeriksaan soundness, dan empat metrik kualitas.

[Mulai di Windows](#mulai-di-windows) · [Praktik UAS BPIC2012](#praktik-uas-bpic2012) · [Eksplorasi log umum](#eksplorasi-log-umum) · [Analisis BPIC17](#analisis-tahap-1--bpic17) · [Analisis Sepsis](#analisis-tahap-2--sepsis) · [Pengujian](#pengujian) · [Dokumentasi](#dokumentasi)

[![Dashboard Studio dengan jumlah case, event, distribusi aktivitas, dan durasi Sepsis](docs/screenshots/sepsis_workspace_dashboard.png)](docs/screenshots/sepsis_workspace_dashboard.png)

## Mulai di Windows

### 1. Siapkan aplikasi

Pasang **Git** dan **Python 3.13**. Jalankan perintah berikut di PowerShell. Jika repository sudah dikloning, buka foldernya dan mulai dari perintah `py`.

```powershell
git clone https://github.com/hanifihsann/BPIC17_Process_Mining.git
Set-Location .\BPIC17_Process_Mining
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade "pip>=26.2"
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 2. Siapkan dataset

Simpan dataset di folder `cases` atau lokasi lain yang mudah dicari. Folder `cases` diisi secara lokal setelah clone. Gunakan tautan DOI pada halaman sumber untuk membuka arsip dataset. Aplikasi menerima **`.xes` dan `.xes.gz`** langsung melalui pemilih berkas atau drag-and-drop.

| File | Penggunaan | Sumber |
|---|---|---|
| `BPI_Challenge_2012.xes` | Log asli untuk praktik UAS. `BPIC2012_A.xes` dibuat melalui ekspor hasil A.1. | [BPI Challenge 2012 · 4TU.ResearchData](https://doi.org/10.4121/uuid:3926db30-f712-4394-aebc-75976070e91f) |
| `BPI Challenge 2017.xes` | Latihan BPIC17 Tahap 1 | [BPI Challenge 2017 · rekaman dataset TU Eindhoven](https://research.tue.nl/p/en/datasets/bpi-challenge-2017) |
| `Sepsis Cases - Event Log.xes` | Discovery dan evaluasi Exercise 11.10 | [Sepsis Cases · rekaman dataset TU Eindhoven](https://research.tue.nl/p/en/datasets/sepsis-cases-event-log) |

XES dari proses apa pun bisa digunakan di **Dashboard, Overview, Case Explorer, Peta dan varian, Filter, Process Discovery, Model Quality, dan Bandingkan model**. Struktur yang diperlukan mencakup `concept:name` pada trace untuk **Case ID**, `concept:name` pada event untuk **aktivitas**, dan `time:timestamp` pada event untuk **waktu kejadian**. Atribut lifecycle dan resource bersifat opsional untuk fitur umum. Preset BPIC17 memeriksa keberadaan aktivitas yang disyaratkan oleh soal.

### 3. Jalankan dan impor

```powershell
.\.venv\Scripts\python.exe main.py
```

Buka **Event log → Import Dataset → Pilih file XES**. Setelah validasi berhasil, klik **Buka Overview**. Halaman impor merangkum berkas sumber. Header dan halaman analisis mengikuti cakupan kerja aktif.

## Panduan menu

| Sidebar | Yang bisa dilakukan |
|---|---|
| **Dashboard** · Home | Lihat jumlah case, event, aktivitas unik, rata-rata durasi, dan grafik dataset aktif. |
| **Event log** · Data | Impor XES, baca statistik dan atribut, telusuri case, lihat **Peta dan varian**, susun **Filter**, atau ekspor log aktif. |
| **Analisis proses** · Proses | Jalankan **Process Discovery** dan **Model Quality** untuk satu model, atau buka **Bandingkan model** untuk ketiga miner. |
| **Latihan BPIC17** · BPIC17 | Jalankan tiga panel yang mencakup empat nomor exercise dan delapan butir jawaban. |
| **Ekspor hasil** · Ekspor | Simpan ringkasan latihan dan daftar case beserta bukti. Ekspor model tersedia di **Process Discovery**, sedangkan hasil evaluasi tersedia di **Model Quality**. |

Satu *case* mewakili satu instans proses, seperti satu pengajuan pinjaman atau satu jalur penanganan pasien. *Event* adalah kejadian dalam case, sedangkan *trace* adalah rangkaian event dalam satu case sesuai urutan aslinya.

Gunakan `Ctrl+O` untuk memilih XES, `Ctrl+1` hingga `Ctrl+5` untuk berpindah workspace, atau `Ctrl+Shift+B` untuk mengganti mode sidebar saat ruang mencukupi.

## Praktik UAS BPIC2012

Log asli yang diuji berisi **13.087 case, 262.200 event, 24 aktivitas unik, dan 4.366 varian**. Saat memulai dari clone baru, unduh dataset dari tabel di atas dan simpan di folder `cases`.

| Bagian | Alur di aplikasi |
|---|---|
| **A · Filter dan bukti** | Impor log asli, buka **Event log → Filter**, susun aturan, lalu klik **Terapkan filter**. **Cakupan kerja** menunjukkan jumlah case, event, aktivitas unik, dan varian. Gunakan **Analisis hasil** untuk menghitung jawaban dan **Case terpilih** untuk membuka trace di Case Explorer. |
| **B · Discovery** | Impor `BPIC2012_A.xes`, buka **Analisis proses → Bandingkan model**, lalu klik **Temukan 3 model**. Tab **Petri net** menampilkan marking awal dan akhir. Di **Struktur dan relasi**, pilih aktivitas dan klik **Analisis relasi dan sorot**. |
| **C · Evaluasi** | Pada halaman yang sama, klik **Evaluasi 3 model**. Tab **Kualitas** membandingkan soundness, fitness, precision, generalization, dan simplicity pada sublog yang sama. |

Setelah **A.1**, klik **Ekspor XES aktif** dan simpan sebagai `BPIC2012_A.xes`. Impor berkas itu untuk **A.5**, lalu kembali ke log asli untuk **A.6–A.7**. Impor ulang `BPIC2012_A.xes` sebelum **B–C** agar ketiga miner memakai hasil A.1 yang berisi **60.849 event**.

Pada sublog yang diuji, Inductive Miner menghasilkan model **Sound** dengan fitness **1,000000**. Gunakan tabel kualitas untuk membahas kelebihan dan trade-off ketiga model. [Hasil A–C dan langkah praktik](docs/uas_bpic2012.md) · [Pembagian tugas lima anggota](docs/uas_bpic2012.md#pembagian-lima-anggota)

[![Perbandingan struktur tiga Petri net dari BPIC2012_A.xes](docs/screenshots/bpic2012_model_comparison.png)](docs/screenshots/bpic2012_model_comparison.png)

## Eksplorasi log umum

1. Impor file lalu buka **Peta dan varian → Peta alur**. Panah menghubungkan dua event yang berturut-turut pada case yang sama. Pilih **Frekuensi** atau **Jeda rata-rata** untuk mengurutkan dan menebalkan jalur. Batas tampilan aktivitas dan jalur hanya mengatur kanvas.
2. Pilih aktivitas atau jalur di peta untuk membuka rincian dan menambahkannya ke filter. Di tab **Varian**, cari urutan aktivitas, lihat jumlah dan cakupan case, lalu buka contoh case atau pilih **Filter varian ini**.
3. Di **Filter**, gunakan prefix aktivitas atau lifecycle untuk memilih event. Gabungkan aturan case berdasarkan aktivitas, titik awal/akhir, hubungan antaraktivitas, tanggal, durasi, atribut, atau varian untuk memilih trace yang lolos dari cakupan event tersebut. Klik **Terapkan filter** untuk melihat Case ID, jumlah event, dan durasi. Klik dua kali pada baris untuk membuka trace di **Case Explorer**.
4. Gunakan **Cakupan kerja** untuk membandingkan log aktif dengan sumber. **Analisis hasil** menghitung case dengan atau tanpa aktivitas, menunjukkan aktivitas yang hilang, dan menemukan case dengan event setelah tanggal tertentu. Buka baris case untuk menelusuri buktinya di **Case Explorer**.
5. **Discovery**, **Model Quality**, dan **Bandingkan model** memakai log aktif. Pada perbandingan model, pilih dua aktivitas atau lebih untuk melihat relasi dan menyorot transisinya. **Ekspor XES aktif** menyimpan log pilihan, sedangkan **Pulihkan log lengkap** mengembalikan cakupan sumber.

Jeda adalah selisih timestamp dua event berturut-turut. Peta mengabaikan selisih negatif saat menghitung rata-rata jeda. Jika kombinasi aturan tidak memilih case berisi event, rapikan aturannya. Cakupan yang sedang aktif tertulis pada header.

Peta alur dan filter mengambil referensi dari alur eksplorasi Disco. [Peta proses](https://fluxicon.com/book/read/mapview/) · [Filter](https://fluxicon.com/book/read/filtering/)

[![Peta langsung diikuti pada Sepsis dengan jumlah event dan detail aktivitas](docs/screenshots/sepsis_flow_map.png)](docs/screenshots/sepsis_flow_map.png)

[Filter pada Sepsis](docs/screenshots/sepsis_case_filters.png) · [Varian proses](docs/screenshots/sepsis_variants.png)

## Analisis Tahap 1 · BPIC17

1. Impor `BPI Challenge 2017.xes`. Dataset yang diuji berisi **31.509 case** dan **1.202.267 event**. Di **Overview → Durasi per case**, pengguna dapat mencari Case ID dan memeriksa durasinya.
2. Buka **Latihan BPIC17**, pilih panel, lalu jalankan analisis.

   | Panel | Hasil yang ditunjukkan |
   |---|---|
   | **11.7 A–E** | A menghitung seluruh case dan B menghitung rata-rata durasi valid. Jawaban A–E ada di **Ringkasan A–E**. Tab **Case terpilih** memuat C yang mencari `O_Accepted`, D yang mencari `O_Refused`, dan E yang mencari case yang berakhir dengan `O_Cancelled`. |
   | **11.15 & 11.18** | **13 case** memiliki minimal dua event pemeriksaan fraud berstatus `complete`. Untuk pemeriksaan berulang oleh resource yang sama, hasilnya **3 case**. |
   | **11.22** | **902 dari 31.509 case (2,862674%)** memiliki `O_Cancelled` sebelum `O_Accepted` dalam trace yang sama. Event lain boleh berada di antaranya. |

3. Dari hasil 11.22, buka `Application_428409768` di **Case Explorer**. Gunakan pemilih bukti untuk melihat `O_Cancelled` di posisi **#19** dan `O_Accepted` di **#43**. Inspector menampilkan detail event yang dipilih.
4. Di **Ekspor hasil**, gunakan **Ekspor Ringkasan ke CSV**. Lalu pilih kategori **11.22** dan klik **Ekspor Daftar Case ke CSV**. Ringkasan berisi **8 jawaban** setelah ketiga panel dijalankan. CSV 11.22 berisi **902 baris case**. Nomor event di GUI dimulai dari 1 dan kolom posisi bukti di CSV dimulai dari 0.
5. Untuk mencoba hitung ulang 11.22, klik **Reset hasil**, lalu **Jalankan ulang**. Pada dataset BPIC17 yang sama, hasilnya kembali menjadi **902 case**.

[![Case Explorer BPIC17 menampilkan event O_Accepted di posisi 43 beserta detail bukti](docs/screenshots/studio_bpic17_case.png)](docs/screenshots/studio_bpic17_case.png)

## Analisis Tahap 2 · Sepsis

### Impor dan siapkan konfigurasi

Impor `Sepsis Cases - Event Log.xes` dan buka **Overview**. Dataset yang diuji berisi **1.050 case, 15.214 event, dan 16 aktivitas unik**. Buka tab **Atribut XES** untuk melihat atribut yang tersedia, lalu klik **Buka Process Discovery**.

[![Overview Sepsis dengan 1.050 case, 15.214 event, 16 aktivitas unik, dan distribusi frekuensi](docs/screenshots/sepsis_overview.png)](docs/screenshots/sepsis_overview.png)

Pulihkan log lengkap di **Filter** jika indikator dataset menunjukkan **Terfilter**. Di discovery, tetapkan **Cakupan event → Semua event** dan **Batas case → Log lengkap**. Pertahankan pengaturan saat mengganti miner agar Alpha dan Inductive memakai case, event, serta urutan yang sama.

### Jalankan discovery dan evaluasi

1. Pilih **Alpha Miner** dengan parameter default, lalu klik **Jalankan discovery**.
2. Periksa Petri net dan buka **Inspector** untuk melihat jumlah case/event, parameter, versi PM4Py, dan waktu discovery. Lingkaran adalah *place*, kotak adalah transisi, panah adalah *arc*, dan **Awal/Akhir** menunjukkan marking. Simbol `τ` menandai transisi tak terlihat.
3. Gunakan **Pas layar** untuk melihat seluruh model, atau perbesar untuk membaca label aktivitas. Tombol **Ekspor** menyimpan diagram dalam PNG atau SVG.
4. Klik **Evaluasi model**. Halaman **Model Quality** menampilkan soundness, fitness, precision, generalization, dan simplicity. Klik **Ekspor CSV** jika ingin menyimpan hasil dan konfigurasi yang dipakai.
5. Simpan hasil Alpha, lalu kembali ke **Process Discovery** dan pilih **Inductive Miner** dengan **Noise threshold = 0,00**. Ulangi discovery dan evaluasi. Halaman **Process Discovery** dan **Model Quality** berfokus pada model yang sedang aktif. Gunakan **Bandingkan model** untuk membuka ketiga miner dalam satu sesi.

[![Petri net Alpha Miner pada Sepsis dengan marking awal dan akhir serta detail eksperimen](docs/screenshots/sepsis_alpha.png)](docs/screenshots/sepsis_alpha.png)

### Baca hasil evaluasi

Angka berikut berasal dari pengujian log Sepsis lengkap dengan PM4Py 2.7.23.13.

| Model | Soundness | Fitness | Precision | Generalization | Simplicity |
|---|---|---:|---:|---:|---:|
| Alpha | **Not Sound** | 0,265890 | 0,442642 | 0,913179 | 0,478261 |
| Inductive | **N/A · batas 60 detik** | 1,000000 | 0,257621 | 0,902453 | 0,622378 |

Soundness memeriksa apakah model bisa mencapai akhir dengan benar dari keadaan yang dapat dijangkau. Fitness mengukur kecocokan replay dengan log. Precision menilai seberapa terbatas perilaku tambahan yang diizinkan. Generalization memperkirakan dukungan perilaku model dari replay, sedangkan simplicity mengukur kesederhanaan struktur Petri net.

Pada Inductive, `N/A` berarti PM4Py belum menghasilkan putusan soundness dalam batas 60 detik. Empat metrik lain berhasil dihitung. Pada eksperimen terpisah dengan **10 case pertama yang sama untuk kedua miner**, Alpha tetap **Not Sound** dan Inductive **Sound**. Hasil ini berlaku untuk model subset. [Laporan eksperimen lengkap](docs/tahap2.md)

[![Model Quality Inductive pada log penuh menampilkan alasan soundness N/A dan empat skor PM4Py](docs/screenshots/sepsis_quality_inductive.png)](docs/screenshots/sepsis_quality_inductive.png)

[Petri net Inductive](docs/screenshots/sepsis_inductive.png) · [Evaluasi Alpha](docs/screenshots/sepsis_quality.png)

## Pembagian tugas Tahap 2

| Anggota | Tanggung jawab | Luaran |
|---|---|---|
| 1 | Revisi Tahap 1 dan regresi BPIC17 | Catatan perubahan, hasil 11.22, dan bukti urutan event di Case Explorer |
| 2 | Impor Sepsis dan konfigurasi eksperimen | Ringkasan log, atribut XES, dan konfigurasi yang sama untuk kedua miner |
| 3 | Alpha Miner dan evaluasi Alpha | Petri net, marking awal/akhir, status soundness, dan empat metrik Alpha |
| 4 | Inductive Miner dan evaluasi Inductive | Petri net, marking awal/akhir, status soundness, dan empat metrik Inductive |
| 5 | Interpretasi hasil kedua model dan verifikasi luaran teknis | Penjelasan soundness dan empat metrik per model, serta pengecekan konfigurasi dan CSV |

[Rincian pembagian dan luaran setiap anggota](docs/pembagian_tahap2.md)

## Pengujian

Verifikasi praktik BPIC2012 mencakup ketujuh filter umum, analisis hasil, ekspor dan impor ulang `BPIC2012_A.xes`, serta discovery, pemeriksaan relasi, dan evaluasi ketiga miner melalui antarmuka aplikasi. Audit sebelumnya juga mereproduksi sembilan konfigurasi Sepsis dengan pemanggilan PM4Py langsung. [Pengujian BPIC2012](docs/uas_bpic2012.md#pengujian-ulang) · [Audit teknis dan akademis](docs/audit/AUDIT_REPORT.md)

```powershell
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m tests.verify_bpic2012 ".\cases\BPI_Challenge_2012.xes"
.\.venv\Scripts\python.exe -m tests.verify_bpic17 ".\cases\BPI Challenge 2017.xes"
.\.venv\Scripts\python.exe -m tests.verify_sepsis ".\cases\Sepsis Cases - Event Log.xes" --artifacts ".\data\uji-sepsis"
.\.venv\Scripts\python.exe -m tests.verify_studio_layout ".\cases\Sepsis Cases - Event Log.xes" ".\data\uji-studio"
```

Versi yang diuji adalah **Python 3.13**, **PySide6 6.11.3**, **PM4Py 2.7.23.13**, **pandas 2.3.3**, dan **PuLP 3.3.0**. Versi terpasang dapat dilihat lewat **Bantuan**. Viewer Petri net dirender langsung dengan Qt.

## Pemecahan masalah

| Gejala | Tindakan |
|---|---|
| Berkas tidak terlihat di dialog impor | Pastikan file berakhiran `.xes` atau `.xes.gz`. Pilih arsip gzip langsung melalui **Import Dataset**. |
| Tombol discovery belum aktif | Tunggu impor selesai dan pastikan atribut wajib valid. Periksa nama dataset aktif pada header. |
| Hasil A.5 berbeda dari panduan | Impor `BPIC2012_A.xes`. Gabungkan aturan **Dimulai dengan** `A_SUBMITTED` dan **Diakhiri dengan** `A_DECLINED`. |
| Soundness menampilkan **N/A · Timeout** | Gunakan **Ulangi soundness tanpa batas waktu** untuk memeriksa kembali model yang belum memiliki status. |
| Preset BPIC17 tidak aktif setelah mengimpor Sepsis | Baca pesan aktivitas yang dibutuhkan preset. Gunakan **Analisis proses** untuk discovery dan evaluasi Sepsis. |
| Hasil sebelumnya hilang setelah mengganti dataset atau pengaturan model | Jalankan kembali analisis dengan dataset dan pengaturan aktif. Ekspor hasil yang ingin disimpan sebelum mengganti model. |
| Diagram terlalu padat | Gunakan **Perbesar**, pemilih aktivitas, atau ekspor SVG agar diagram tetap terbaca saat diperbesar. |
| Jendela tidak tampil setelah pengujian offscreen | Jalankan `Remove-Item Env:QT_QPA_PLATFORM -ErrorAction SilentlyContinue` di PowerShell, lalu buka kembali aplikasi. |

## Struktur proyek

| Lokasi | Isi |
|---|---|
| `main.py` | Entry point aplikasi desktop |
| `gui/` | Halaman, navigasi, state dataset aktif, viewer, dan worker |
| `modules/` | Impor dan validasi XES, filter case, peta dan varian, analisis BPIC17, discovery, evaluasi, dan ekspor |
| `tests/` | Pengujian otomatis dan skenario GUI untuk dataset asli |
| `docs/` | Instruksi, catatan revisi, laporan eksperimen, audit, dan screenshot |
| `requirements.txt` | Daftar dependency yang dipakai untuk instalasi |

## Dokumentasi

| Dokumen | Isi |
|---|---|
| [Panduan UAS BPIC2012](docs/uas_bpic2012.md) | Urutan praktik, hasil A–C, dan pembagian tugas lima anggota |
| [Instruksi resmi Tahap 2](docs/Instruksi_Proyek_Tahap_2_Sepsis_PM4Py.md) | Ketentuan Exercise 11.10, fitur wajib, dan rubrik |
| [Revisi Tahap 1](docs/revisi_tahap1.md) | Perubahan antarmuka dan kompatibilitas impor beserta bukti regresi BPIC17 |
| [Eksperimen Tahap 2](docs/tahap2.md) | Protokol, konfigurasi, hasil log penuh dan subset, serta cara reproduksi |
| [Luaran teknis Tahap 2](docs/luaran_teknis_tahap2.md) | Daftar berkas dan langkah memeriksa konfigurasi, model, dan CSV |
| [Audit Tahap 2](docs/audit_tahap2.md) dan [audit UI Studio](docs/studio_ui.md) | Implementasi F08–F12, alur GUI, dan hasil verifikasi |
| [Audit teknis dan akademis](docs/audit/AUDIT_REPORT.md) | Matriks kepatuhan, verifikasi PM4Py independen, perbandingan CSV, performa, dan regresi |
| [Laporan Tahap 1](docs/test_report.md) | Hasil pengujian analisis BPIC17 dan ekspor |

## Kontribusi pengembangan Tahap 1

| Anggota | Tanggung jawab |
|---|---|
| 1 | Impor XES, validasi atribut, dan Overview |
| 2 | Exercise 11.7 A–E dan ekspor CSV |
| 3 | Exercise 11.15 dan 11.18 |
| 4 | Exercise 11.22, Case Explorer, dan matriks pengujian |
| 5 | Integrasi antarmuka, navigasi, state, dan worker desktop |
