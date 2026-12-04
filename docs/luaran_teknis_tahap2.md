# Luaran teknis Tahap 2

Daftar berkas untuk memeriksa dan mereproduksi hasil Exercise 11.10. Penanggung jawabnya tercatat pada [pembagian tugas kelompok](pembagian_tahap2.md).

## Berkas untuk pemeriksaan

| Luaran | Lokasi dan kegunaan |
|---|---|
| Source code terintegrasi dan petunjuk menjalankan | [README](../README.md#mulai-di-windows), [`main.py`](../main.py), [`gui/`](../gui), dan [`modules/`](../modules) |
| Daftar dependency | [`requirements.txt`](../requirements.txt) |
| Revisi dan bukti uji ulang Tahap 1 | [Catatan revisi](revisi_tahap1.md) dan [laporan regresi](test_report.md). Masukan kelas dilengkapi dari catatan kelompok. |
| Konfigurasi eksperimen | [Dataset, atribut, cakupan, preprocessing, parameter, dan versi PM4Py](tahap2.md#dataset-dan-protokol) |
| Hasil per model | [Log lengkap](tahap2.md#log-lengkap) dan [subset](tahap2.md#subset-pengganti-untuk-soundness). Ekspor CSV dari **Model Quality** untuk setiap model. |
| Dokumentasi teknis dan verifikasi | [Audit F08–F12](audit_tahap2.md), [audit Studio](studio_ui.md), dan [cara mereproduksi eksperimen](tahap2.md#reproduksi-dan-bukti) |

## Pemeriksaan hasil

1. Cocokkan jumlah case, event, dan aktivitas serta parameter setiap model dengan metadata di **Inspector**.
2. Cocokkan status soundness dan keempat skor di **Model Quality** dengan CSV untuk model dan cakupan log tersebut. Jika soundness bernilai `N/A`, catat penyebab yang ditampilkan.
3. Saat mereproduksi subset, gunakan jumlah case pertama yang sama untuk kedua miner. Simpan hasil subset dengan nama yang mencantumkan cakupannya.
4. Lengkapi [catatan revisi](revisi_tahap1.md#pelengkapan-catatan-masukan-kelas) dengan masukan kelas yang diterima kelompok, perubahan terkait, dan bukti uji ulang.
