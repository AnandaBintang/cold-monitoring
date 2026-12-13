# Uji beban penerimaan data (T-70)

Mengukur NFR-01 (permintaan hingga 100 item), NFR-03 (beberapa perangkat aktif bersamaan), dan jeda deteksi (NFR-04). Alat: `backend/tools/loadtest.py`. Dokumen ini hanya memuat angka yang benar-benar terukur, dan tidak menilai lulus atau gagal karena SRS tidak menyebut ambang angka (hanya "waktu wajar").

## Lingkungan

| Komponen | Nilai |
|---|---|
| Mesin | MacBook dengan Apple M2, 8 inti, RAM 16 GB, macOS (Darwin 25.6) |
| PostgreSQL | 16, di dalam Docker (mesin virtual Docker: 8 CPU, 8 GB), port lokal |
| API | uvicorn, 2 proses (sama dengan `deploy/coldchain-api.service`), Python 3.11 |
| Worker | 1 proses `python -m app.worker`, interval polling 10 detik, model sintetis `dt-demo` |
| Klien beban | `tools.loadtest` di mesin yang sama, lewat `127.0.0.1` |
| Tanggal | 14 Desember 2026 |

Database dibuat baru sebelum pengukuran. Tidak ada nginx atau TLS di jalur ini.

## Skenario

Tiap perangkat punya pengiriman sendiri dan mengirim batch 100 item secara berurutan. "Jeda 0" berarti batch berikutnya dikirim segera setelah respons sebelumnya (tekanan maksimum, jauh di atas perilaku perangkat nyata).

| Skenario | Perangkat | Jeda | Durasi |
|---|---|---|---|
| A. Dasar | 1 | 0 | 20 dtk |
| B. Tekanan | 10 serentak | 0 | 30 dtk |
| C. Berkala | 10 serentak | 5 dtk | 30 dtk |

## Hasil (setelah perbaikan, satu kali jalan per skenario)

Latensi diukur di sisi klien per permintaan 100 item, dalam detik.

| Skenario | Permintaan | Kode status | Rata-rata | Median | p95 | p99 | Maks | Item/dtk |
|---|---|---|---|---|---|---|---|---|
| A | 213 | semua 200 | 0,094 | 0,083 | 0,162 | 0,174 | 0,177 | 1.063 |
| B | 1.545 | semua 200 | 0,194 | 0,257 | 0,301 | 0,318 | 0,336 | 5.129 |
| C | 60 | semua 200 | 0,120 | 0,107 | 0,241 | 0,244 | 0,247 | 195 |

Integritas: pada ketiga skenario jumlah baris di tabel `measurements` sama persis dengan jumlah item yang dikonfirmasi `accepted` (21.300; 154.500; 6.000). Tidak ada galat di log API maupun worker.

Jeda deteksi: setelah beban berhenti, semua pengukuran sudah punya hasil dalam 1,4 detik (skenario B, 154.500 hasil) dan 0 detik (skenario C). Worker mengikuti laju penerimaan, jadi tidak ada antrean yang menumpuk pada beban ini.

## Temuan: bug yang hanya muncul di bawah beban

Pada jalan pertama, sekitar 9 persen permintaan menerima 503 (termasuk pada satu perangkat), dengan galat PostgreSQL `no unique or exclusion constraint matching the ON CONFLICT specification` di langkah antrean job. Penyebab: predikat indeks parsial dikirim sebagai parameter terikat; setelah beberapa eksekusi psycopg memakai rencana generik yang tidak bisa mencocokkannya. Batch di-rollback sebelum acknowledgment sehingga tidak ada data hilang dan perangkat cukup mengirim ulang, tetapi ini mengganggu. Diperbaiki di commit `fix(ingest)` dan dijaga tes regresi `test_many_consecutive_batches_on_pooled_connections_never_fail`. Semua angka di atas berasal dari jalan setelah perbaikan.

## Batasan yang harus dibaca bersama angka

- Klien dan server berbagi satu mesin, jadi angka ini menunjukkan perilaku aplikasi, bukan kapasitas server produksi, dan klien ikut memakai CPU.
- PostgreSQL berjalan di mesin virtual Docker. Server Linux dengan disk dan konfigurasi lain akan berbeda.
- Setiap skenario dijalankan sekali; tidak ada pengulangan, jadi variasi antar jalan belum diketahui.
- Model deteksi adalah pohon keputusan kecil dari data sintetis. Model nyata yang lebih besar bisa lebih lambat dan mengubah jeda deteksi.
- Beban hanya menulis. Kecepatan baca (dashboard, riwayat, CSV) pada ratusan ribu baris tidak diukur.
- Jalur nyata punya nginx dan TLS di depan API, yang menambah latensi; itu tidak ikut terukur.
- Perangkat nyata mengirim jauh lebih jarang daripada skenario B. Skenario C lebih mendekati pemakaian wajar.

## Cara mengulang

Hanya terhadap database uji yang bisa dibuang (alat ini membuat data dengan awalan `LT-`):

```bash
cd backend
python -m tools.create_admin                      # sekali, di database baru
python -m app.worker &                            # agar jeda deteksi terukur
python -m tools.loadtest --devices 10 --duration 30 --wait-detection 300
python -m tools.loadtest --devices 10 --duration 30 --interval 5 --wait-detection 120
```

Ulangi di server yang akan dipakai, dengan nginx di depan, dan catat spesifikasinya di tabel Lingkungan.
