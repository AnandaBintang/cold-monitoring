# Uji beban: penerimaan dan pembacaan data (T-70)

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

## Kecepatan baca pada data besar

Alat: `backend/tools/readbench.py`. Database diisi 483.200 pengukuran lewat `tools.loadtest` (10 perangkat, 100 detik, semua punya hasil deteksi), tersebar di 10 pengiriman aktif; pengiriman contoh berisi 41.500 pengukuran. Lingkungan sama dengan di atas, satu klien, tiap baris diulang 5 kali (traceability dan CSV 2 kali).

| Endpoint | Median (dtk) | Maks (dtk) | Catatan |
|---|---|---|---|
| `GET /shipments` | 0,003 | 0,005 | 10 pengiriman |
| `GET /dashboard/summary` | **0,923** | **2,283** | 10 pengiriman aktif; halaman ini dimuat ulang tiap 30 detik |
| `GET .../measurements?limit=100` | 0,009 | 0,016 | |
| `GET .../measurements?limit=500` | 0,016 | 0,018 | |
| `GET .../measurements?limit=500`, halaman ke-81 | 0,014 | 0,036 | kursor keyset: halaman dalam tidak melambat |
| `GET .../anomalies?limit=500` | 0,128 | 0,225 | |
| `GET .../traceability` | 1,825 | 2,202 | seluruh data: 17,2 MB, 41.500 pengukuran |
| `GET .../report` (CSV) | 5,214 (sebelum perbaikan; sesudahnya sekitar 1,2 dtk, lihat di bawah) | 5,270 | seluruh data: 6,7 MB, 41.500 baris |

Riwayat berhalaman cepat dan tidak melambat di halaman dalam. Tiga hal menonjol:

1. **Dashboard summary lambat, lalu diperbaiki.** Sebelum perbaikan, sekitar 0,8 dari 0,9 detik adalah hitungan jumlah anomali, yang memindai hasil deteksi semua pengukuran pada pengiriman aktif (sebanding dengan jumlah baris). Perbaikan (migrasi 0003): indeks parsial pada hasil berlabel `ANOMALI`, dan hitungan dimulai dari hasil Anomali lalu membuang yang sudah punya hasil lebih baru. Diukur ulang pada data sebesar yang sama (496.000 baris, 10 pengiriman aktif, 8 ulangan):

   | Keadaan data | Median dashboard summary | Hitungan anomali saja |
   |---|---|---|
   | Sebelum perbaikan (483.200 baris) | 0,923 dtk | sekitar 0,8 dtk |
   | Sesudah, kasus terburuk: hampir semua baris Anomali (495.990) | 0,186 dtk | 0,166 dtk |
   | Sesudah, kasus realistis: anomali jarang (494, sekitar 0,1%) | 0,014 dtk | 0,003 dtk |

   Data sintetis alat uji kebetulan berlabel hampir semua Anomali, jadi baris tengah adalah kasus terburuk bagi indeks parsial; baris terakhir diperoleh dengan mengubah label sebagian besar hasil menjadi Normal di database uji. Waktunya kini mengikuti jumlah anomali, bukan jumlah pengukuran. Semantik "hanya hasil terbaru per pengukuran yang dihitung" dijaga tes `test_summary_anomaly_count_uses_only_the_latest_result_per_measurement`.
2. **Unduhan CSV lambat, lalu diperbaiki.** Pengukuran awal: 5,2 detik untuk 41.500 baris. Profil menunjukkan penyebab utamanya bukan pembacaan data (di dalam proses hanya 1,0 detik untuk 40.000 baris) melainkan respons yang dialirkan **satu potongan kecil per baris**, tiap potongan menyeberang ke thread pool. Perbaikan: seluruh pengukuran dibaca per potongan 2.000 baris (kursor keyset, koneksi dilepas di antara potongan) dan dikirim sebagai satu string per potongan. Diukur pada database tersendiri berisi satu pengiriman dengan 40.000 pengukuran, lewat HTTP, 4 ulangan:

   | | Sebelum | Sesudah |
   |---|---|---|
   | Waktu unduh (median) | 4,80 dtk | 1,23 dtk |
   | Puncak memori Python saat membaca | 105,7 MB (memuat semua baris; ukuran pola lama via `traceability`) | 10,5 MB, tidak ikut tumbuh bersama data |

   Isi CSV tidak berubah, dan tes membuktikan potongan berukuran 1 sampai 12 menghasilkan berkas identik dengan potongan besar, termasuk pengukuran berwaktu ukur sama tepat di batas potongan. Catatan: unduhan bukan snapshot tunggal; pengukuran yang tiba selama unduhan berlangsung bisa ikut atau tidak, sama seperti paginasi kursor. Angka "Sebelum" di tabel di atas (5,2 dtk pada 41.500 baris) berasal dari database lain; perbandingan sebelum dan sesudah di sini memakai data yang sama.
3. **Traceability mengembalikan seluruh pengukuran** (17 MB untuk 41.500 baris). Cukup untuk saat ini, tetapi bukan untuk pengiriman dengan ratusan ribu baris.

Tidak diukur: banyak pengguna membaca bersamaan, serta pengiriman yang sudah selesai (tidak ikut dashboard).

## Batasan yang harus dibaca bersama angka

- Klien dan server berbagi satu mesin, jadi angka ini menunjukkan perilaku aplikasi, bukan kapasitas server produksi, dan klien ikut memakai CPU.
- PostgreSQL berjalan di mesin virtual Docker. Server Linux dengan disk dan konfigurasi lain akan berbeda.
- Setiap skenario dijalankan sekali; tidak ada pengulangan, jadi variasi antar jalan belum diketahui.
- Model deteksi adalah pohon keputusan kecil dari data sintetis. Model nyata yang lebih besar bisa lebih lambat dan mengubah jeda deteksi.
- Pengukuran baca memakai satu klien; tidak ada pembacaan serentak.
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
ADMIN_PASSWORD=... python -m tools.readbench      # uji baca, setelah database terisi
```

Ulangi di server yang akan dipakai, dengan nginx di depan, dan catat spesifikasinya di tabel Lingkungan.
