# Process Intelligence Studio

Aplikasi desktop PySide6 dan PM4Py untuk memuat event log XES, menelusuri trace, membangun Petri net, dan mengevaluasi model. **Tahap 1** berisi preset analisis BPI Challenge 2017. **Tahap 2** menjalankan Exercise 11.10 pada Sepsis Cases Event Log dan dapat dipakai dengan XES lain yang memenuhi atribut wajib.

Satu *case* mewakili satu instans proses, misalnya satu pengajuan pinjaman atau satu jalur penanganan pasien. *Event* adalah kejadian dalam case tersebut. *Trace* adalah rangkaian event dari satu case menurut urutan asli log.

[Dashboard Sepsis](docs/screenshots/sepsis_dashboard.png) · [Petri net Alpha](docs/screenshots/sepsis_alpha.png) · [Model Quality](docs/screenshots/sepsis_quality.png) · [Audit redesign Studio](docs/studio_ui.md)

[Panduan video Tahap 2](docs/demo_tahap2.md) · [Eksperimen dan hasil](docs/tahap2.md) · [Audit pengujian](docs/audit_tahap2.md) · [Revisi Tahap 1](docs/revisi_tahap1.md)

## Instalasi Windows

Pasang Git dan Python 3.13. Bila sudah berada di folder repository, langsung jalankan langkah pembuatan virtual environment.

```powershell
git clone https://github.com/hanifihsann/BPIC17_Process_Mining.git
Set-Location .\BPIC17_Process_Mining
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

Versi uji meliputi PySide6 6.11.3, PM4Py 2.7.23.13, pandas 2.3.3, dan PuLP 3.3.0. PuLP menyediakan solver yang dipilih PM4Py untuk invariant pada soundness. Viewer Petri net dirender langsung di Qt dan berjalan tanpa instalasi Graphviz. Lihat versi terpasang lewat **Bantuan → About**.

## Navigasi Studio

- **Home** membuka dashboard. Distribusi aktivitas dan histogram durasi dihitung dari log aktif.
- **Data** membuka **Import Dataset**, **Overview**, dan **Case Explorer**. Seret satu berkas XES ke halaman impor atau gunakan `Ctrl+O`. Di Case Explorer, pilih baris event untuk membaca detail di **Inspector**.
- **Proses** membuka **Process Discovery** dan **Model Quality**. **Inspector** menampilkan metadata tanpa menutup kanvas. Seret pemisah panel untuk mengatur lebar.
- **BPIC17** berisi tiga panel latihan Tahap 1. **Ekspor** menyediakan CSV latihan dan akses ke ekspor model.
- Sidebar menyesuaikan lebar jendela. Tombol panel atau `Ctrl+Shift+B` beralih antara label lengkap dan tampilan ringkas ketika ruang mencukupi. Gunakan `Ctrl+1` hingga `Ctrl+5` untuk berpindah workspace.
- Tombol **Gelap** atau **Terang** mengubah tema selama sesi. **Bantuan** dan `F1` membuka About.

## Siapkan event log

Simpan file lokal di `cases` atau folder lain yang bisa diakses. Pilih `.xes` atau `.xes.gz` langsung melalui **Import Dataset**.

| Dataset | Penggunaan | Sumber |
|---|---|---|
| `BPI Challenge 2017.xes` | Demo preset pinjaman Tahap 1 | [BPI Challenge 2017 · 4TU](https://data.4tu.nl/articles/_/12696884/1) |
| `Sepsis Cases - Event Log.xes` | Demo Exercise 11.10 dan metrik kualitas | [Sepsis Cases · DOI 4TU](https://doi.org/10.4121/uuid:915d2bfb-7e84-49ad-a286-dc35f063a460) |
| XES lain | Dashboard, Overview, Case Explorer, discovery, dan evaluasi | Pakai `concept:name` pada trace sebagai Case ID, `concept:name` pada event sebagai aktivitas, serta `time:timestamp` sebagai timestamp. |

Atribut lifecycle dan resource opsional untuk fitur umum. Jika validasi gagal, perbaiki atribut atau pilih file lain. Aplikasi mempertahankan dataset aktif jika pengganti gagal dimuat.

## Demo Tahap 2

1. Impor Sepsis. Ringkasan XES yang diuji berisi **1.050 case · 15.214 event · 16 aktivitas**.
2. Dari **Overview**, klik **Buka Process Discovery**. Pilih **Alpha Miner**, **Semua event**, dan **Log lengkap**. Klik **Jalankan discovery**. Alpha memakai parameter default.
3. Periksa **Petri net** dan buka **Inspector** untuk detail eksperimen. Lingkaran adalah place, kotak menunjukkan aktivitas, `τ` adalah transisi tak terlihat, dan **Awal/Akhir** menandai token. Gunakan **Pas layar**, tombol zoom, **Ctrl + roda mouse**, pemilih aktivitas, atau **Perbesar**. **Ekspor** menyimpan seluruh diagram dalam PNG atau SVG.
4. Klik **Evaluasi model**. Halaman **Model Quality** menjalankan soundness, fitness, precision, generalization, dan simplicity. Buka diagnostik jika tersedia atau klik **Ekspor CSV** untuk menyimpan kelima hasil dan konfigurasi model.
5. Kembali ke **Process Discovery** dan ulangi dengan **Inductive Miner**, `noise_threshold = 0.0`, serta cakupan yang sama. Heuristics Miner tersedia sebagai tambahan.
6. Jika soundness tampil **N/A**, baca alasannya. Pada log Sepsis lengkap, Inductive mencapai batas 60 detik di pemeriksaan PM4Py. Empat metrik tetap dihitung. Untuk mengulang eksperimen subset, gunakan **Batas case** yang sama di kedua miner. [Hasil log penuh dan subset](docs/tahap2.md)

## Demo Tahap 1

Gunakan BPI Challenge 2017 versi 1. File XES lain tetap bisa dipakai untuk fitur umum. Preset BPIC17 memberi alasan jika aktivitas soal tidak tersedia.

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

## Pengujian dan pemecahan masalah

```powershell
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m tests.verify_bpic17 ".\cases\BPI Challenge 2017.xes"
.\.venv\Scripts\python.exe -m tests.verify_sepsis ".\cases\Sepsis Cases - Event Log.xes" --artifacts ".\data\uji-sepsis"
.\.venv\Scripts\python.exe -m tests.verify_studio_layout ".\cases\Sepsis Cases - Event Log.xes" ".\data\uji-studio"
```

- Jika berkas tidak muncul di pemilih, periksa ekstensi `.xes` atau `.xes.gz`. Arsip gzip dapat diimpor langsung tanpa mengganti ekstensi.
- Jika tombol discovery belum aktif, pastikan impor selesai dan valid. Jalankan discovery lagi setelah mengubah algoritma, cakupan, atau parameter.
- Jika diagram padat, gunakan **Perbesar** dan fokus aktivitas. Ekspor PNG dan SVG mencakup seluruh model meski area layar sedang diperbesar.
- Hasil evaluasi berlaku untuk log dan model yang tercantum pada halaman. Kegagalan per metrik menghasilkan N/A beserta alasan.
- Untuk menjalankan tes tanpa menampilkan jendela, gunakan `$env:QT_QPA_PLATFORM = "offscreen"`. Kembalikan pengaturan normal dengan `Remove-Item Env:QT_QPA_PLATFORM` sebelum demo.

## Struktur dan kontribusi

| Penanggung jawab | Bagian |
|---|---|
| Anggota 1 | Impor, validasi, dan overview di `modules/data_loader.py`, `modules/overview.py`, dan `gui/import_overview_page.py` |
| Anggota 2 | Exercise 11.7 A–E dan ekspor CSV di `modules/exercise_117.py`, `modules/export_csv.py`, dan panel terkait |
| Anggota 3 | Exercise 11.15/11.18 di `modules/exercise_115_118.py` dan panel terkait |
| Anggota 4 | Exercise 11.22, Case Explorer, dan matriks pengujian di `modules/exercise_1122.py`, `modules/case_explorer.py`, dan panel terkait |
| Anggota 5 | Integrasi desktop di `main.py`, `gui/main_window.py`, `gui/app_state.py`, `gui/workers.py`, dan `gui/widgets/` |

`main.py` adalah entry point. `gui/` berisi navigasi, worker dan halaman, `modules/` berisi logika pemrosesan, `tests/` berisi pengujian dan langkah reproduksi, dan `docs/` berisi panduan serta bukti. Hasil dan dataset aktif diikat melalui `AppState`; impor valid berikutnya menginvalidasi hasil lama.
