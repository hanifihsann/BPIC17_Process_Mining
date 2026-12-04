# Process Intelligence Studio · audit redesign

Redesign dikerjakan di branch `feature/process-intelligence-studio` dengan meneruskan pekerjaan Sepsis yang sudah ada. Aplikasi memakai Python, PySide6 Widgets, QSS, QPainter, QGraphicsView, dan PM4Py. Atribut XES wajib, aturan preset, serta konfigurasi eksperimen tetap merujuk pada instruksi proyek. [Tahap 1](test_report.md) · [Tahap 2](Instruksi_Proyek_Tahap_2_Sepsis_PM4Py.md)

## Temuan dan perubahan

| Audit sebelum redesign | Implementasi |
|---|---|
| Daftar navigasi panjang menampilkan fitur umum dan preset sekaligus. | Sidebar lima workspace, tab kontekstual, header dataset global, dan pintasan keyboard. Sidebar menampilkan label lengkap bila ruang mencukupi dan meringkas otomatis saat jendela dipersempit. Qt mengingat tab terakhir dari setiap workspace selama sesi. |
| Dashboard memiliki satu grafik aktivitas dengan sedikit konteks durasi. | Ringkasan dataset menjadi satu panel utama. Ada grafik frekuensi dan histogram durasi dari data aktual. Import, Overview, discovery, dan pencarian case tersedia dari Dashboard. |
| Impor bertumpu pada dialog. Informasi atribut hanya ada pada halaman impor. | Drop satu file lokal atau gunakan dialog. Validasi berada di halaman impor dan pemetaan tersedia di tab **Atribut XES** pada Overview. |
| Detail eksperimen berpindah ke tab yang menutup diagram. | Petri net menjadi bagian terbesar. Inspector dapat ditutup atau di-resize sambil model tetap tampil. Model yang sama bisa diekspor sebagai PNG atau SVG. |
| Case Explorer punya dua panel, dan atribut asli event tidak tersedia dari trace. | Daftar case, trace, dan inspector event berdampingan. Klik baris atau lompat ke bukti untuk melihat atribut dari sumber yang sama. Kolom tambahan muncul ketika panel cukup lebar. |
| Metrik kualitas menumpuk di bawah identitas model. | Soundness punya panel diagnostik di samping empat metrik dengan skala netral 0–1. Pada layout sempit, panel disusun vertikal. |
| Tema gelap sistem Windows dapat membuat sebagian kontrol tampak pucat. | Token Light/Dark dipakai oleh QSS, grafik, dan kanvas. Audit visual juga memperbaiki kontras rail, indikator zoom, dan panah kontrol. |

## Arsitektur dan performa

`gui/styles.py` menyimpan token, palet, dan QSS bersama. `gui/widgets/studio_chrome.py` menangani rail dan ikon. `gui/widgets/inspector.py` menyediakan panel yang bisa di-resize dengan ambang collapse. `gui/widgets/log_charts.py` melukis grafik dari ringkasan, dan histogram dihitung di worker impor. Case Explorer membaca atribut dari satu event lewat indeks case. Pergantian tema hanya menggambar ulang scene dari model aktif. Penyusunan data model dan penulisan PNG/SVG memakai worker.

Dalam satu pengukuran Windows pada skala 125%, konstruksi shell hingga Qt memproses tampilan awal tercatat sekitar 0,36 detik sebelum redesign dan 0,31 detik dalam pengujian Studio. Angka ini tidak mencakup startup Python atau impor XES. Belum ada perbandingan memori idle atau pascaimpor yang terukur.

## Verifikasi

- Suite otomatis bertambah dari **88 menjadi 90 tes lulus**. Tes mencakup navigasi keyboard dan perubahan mode sidebar, tab yang diingat, drop XES, histogram, inspector bukti, tema, ekspor SVG, pergantian model, dan penghapusan hasil ketika dataset diganti.
- BPIC17 penuh diverifikasi lewat GUI. Seluruh delapan jawaban, event bukti, reset, dan jumlah baris CSV sama dengan baseline.
- GUI Sepsis memeriksa Alpha dan Inductive pada 1.050 case dan 15.214 event serta subset bersama. Status dan empat skor tiap model cocok dengan hasil eksperimen terdahulu. Soundness Inductive penuh tetap N/A karena batas 60 detik. [Rincian eksperimen](tahap2.md)
- Uji tambahan memakai XES sintetis alur gudang dengan dua case dan enam event tanpa lifecycle atau resource. Impor, Overview, Case Explorer, Alpha, dan Inductive berjalan. Preset BPIC17 memberi alasan ketidakcocokan aktivitas.
- Pemeriksaan tata letak mencakup **1366 × 768**, **1600 × 900**, **1920 × 1080**, dan **780 × 540** pada Qt offscreen. Pemeriksaan visual native memakai Windows pada skala **125%**. Viewer mempertahankan tombol utama, inspector dapat ditutup, dan jendela besar dibuka untuk model yang padat.
- Ekspor PNG dibaca kembali oleh Qt. Ekspor SVG dibuka oleh `QSvgRenderer`. Evaluasi Sepsis memeriksa bahwa event loop Qt terus memproses timer selama worker aktif.

## Bukti visual

[Dashboard sebelum redesign](screenshots/studio_before_dashboard.png) · [Dashboard sesudah](screenshots/sepsis_dashboard.png) · [Discovery tema gelap](screenshots/studio_discovery_dark.png) · [Model Quality](screenshots/sepsis_quality.png)

```powershell
.\.venv\Scripts\python.exe -m tests.verify_studio_layout ".\cases\Sepsis Cases - Event Log.xes" ".\data\uji-studio"
```

Untuk ukuran jendela yang tepat tanpa batas monitor fisik, set `$env:QT_QPA_PLATFORM = "offscreen"` dan tambahkan `--layout-only`. Jalankan kembali dengan platform Windows untuk memeriksa skala DPI aktual, palette, serta perilaku dialog.
