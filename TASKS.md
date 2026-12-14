# TASKS

Backlog berurutan. Kerjakan satu tugas dalam satu waktu, dari atas ke bawah kecuali ditandai paralel. Centang hanya setelah kriteria selesai terpenuhi dan `pytest` hijau.

Kode FR merujuk SRS v1.1. Kode D merujuk `docs/DECISIONS.md`. Tugas yang bergantung pada keputusan terbuka ditandai **[tunggu D-xx]**; ambil usulan di DECISIONS, tulis asumsinya di laporan, dan minta konfirmasi sebelum dianggap final.

Definisi selesai berlaku untuk semua tugas:
1. Kriteria tugas terpenuhi.
2. Tes baru ditulis dan seluruh `pytest` lulus (laporkan jumlahnya).
3. `docs/API.md` atau dokumen lain yang terdampak diperbarui pada perubahan yang sama.
4. Variabel lingkungan baru masuk `.env.example` dan README.
5. Tidak ada fitur di luar cakupan (AGENTS.md bagian 2).

## Fase 0. Fondasi (selesai)

- [x] T-00 Kerangka proyek: FastAPI, SQLAlchemy, Alembic, Docker Compose PostgreSQL, `.env.example`.
- [x] T-01 Migrasi 0001: sembilan tabel dengan constraint dan indeks SDD bab 5.
- [x] T-02 `POST /measurements` (M4, FR-09 sampai FR-22): autentikasi perangkat, validasi per item, idempotensi, acknowledgment per item, batas batch, penggabungan `analysis_jobs`, audit. 17 tes lulus di PostgreSQL 16.
- [x] T-03 `tools/seed.py` dan `tools/simulator.py`; terverifikasi terhadap API yang berjalan.
- [x] T-04 README awal, `AGENTS.md`, dan dokumen di `docs/`.

## Fase 1. Autentikasi dan pengguna (M1, M2)

- [x] T-10 **Putuskan jenis token (D-04)** dan catat di DECISIONS bagian A. Usulan: token acak buram disimpan sebagai hash di tabel sesi, atau JWT berumur pendek. Pilih yang paling sederhana yang memenuhi kebutuhan.
- [x] T-11 `POST /auth/login`, dependency `get_current_user` dan `require_role(...)` di `api/deps.py` (FR-01, FR-02).
  - Selesai bila: kredensial salah memberi 401 dengan pesan umum; pengguna nonaktif tidak bisa login; peran yang tidak berhak mendapat 403; login gagal dan berhasil tercatat di `audit_logs` tanpa kata sandi.
- [x] T-12 CRUD pengguna untuk `ADMINISTRATOR` (FR-03): `GET/POST /users`, `GET/PUT /users/{id}`.
  - Selesai bila: username unik (409 untuk duplikat); peran di luar tiga nilai: 422; nonaktifkan memakai `is_active`, bukan hapus; menonaktifkan Administrator aktif terakhir ditolak; respons tidak pernah memuat hash.

## Fase 2. Pengiriman dan perangkat (M3, M8)

- [x] T-20 Pindahkan `_audit` dari `ingestion.py` ke `services/audit.py` dan pakai ulang di ingest (NFR-08). Perilaku ingest tidak berubah; 17 tes lama tetap lulus.
- [x] T-21 `POST /devices`, `GET /devices` (FR-07), hanya `ADMINISTRATOR`.
  - Selesai bila: kredensial perangkat dibangkitkan acak, ditampilkan sekali di respons pembuatan, disimpan sebagai hash; daftar tidak pernah menampilkan kredensial.
- [x] T-22 `POST/GET /shipments`, `PUT /shipments/{id}`, `POST /shipments/{id}/close` (FR-04 sampai FR-06).
  - Selesai bila: Shipment ID dibangkitkan sistem (`SHP-{tahun}-{urut}`) dengan nomor urut diambil di dalam transaksi (uji dua permintaan paralel tidak menghasilkan ID sama); ubah pengiriman `SELESAI`: 409; penutupan mengisi `closed_at` dan `detached_at` relasi terbuka dalam satu transaksi.
- [x] T-23 `POST /shipments/{id}/devices` (FR-08).
  - Selesai bila: perangkat tak terdaftar atau nonaktif: 422; perangkat yang masih terpasang aktif di pengiriman lain: 409; relasi memakai `attached_at` yang benar sehingga validasi rentang di ingest bekerja.

## Fase 3. Deteksi anomali (M5) **[tunggu D-20, D-14, D-07]**

Baca `docs/ML_SPEC.md` sebelum mulai.

- [x] T-30 **Putuskan sumber label dan fitur awal** (D-20, D-14) bersama tim ML dan Teknik Logistik. Tulis hasilnya di `ml/README.md` dan DECISIONS. Tanpa ini, T-33 dan T-34 tidak boleh melaporkan metrik.
- [x] T-31 `app/ml/features.py`: `FeatureBuilder` dari pengukuran saat ini dan pendahulu menurut `measured_at` (FR-25, FR-26).
  - Selesai bila: tes membuktikan pendahulu ditentukan oleh `measured_at` (bukan `id`), pengukuran pertama diperlakukan sesuai D-07, dan hanya perangkat dan pengiriman yang sama yang dipakai.
- [x] T-32 `services/detection.py` dan `app/worker.py`: ambil job `PENDING`, proses berurutan, *upsert* `detection_results` per `(measurement_id, model_version)`, tandai `DONE` atau `FAILED` (FR-23, FR-24, FR-27).
  - Selesai bila: menjalankan job dua kali tidak membuat baris ganda; model gagal dimuat membuat job `FAILED` sementara `POST /measurements` tetap berjalan; job `RUNNING` yang kedaluwarsa dikembalikan ke `PENDING`; hasil muncul dalam kurang dari 1 menit pada interval polling bawaan (NFR-04). Gunakan model kecil yang dilatih di dalam tes.
- [x] T-33 Reprocessing data terlambat (FR-28, FR-29).
  - Selesai bila: tes mengirim data baru, memproses, lalu mengirim data lama yang menyela; setelah worker jalan lagi, jumlah baris hasil sama dengan jumlah pengukuran dan label pengukuran terdampak dihitung ulang.
- [x] T-34 `ml/train.py` dan `ml/evaluate.py` (FR-30): pembagian per pengiriman atau waktu, artefak `dt-<versi>.joblib` dengan metadata, laporan *confusion matrix*, *precision*, *recall*, F1.
  - Selesai bila: skrip berjalan end to end pada dataset yang terdokumentasi. Bila hanya dataset sintetis tersedia, laporan diberi label "sintetis, hanya uji pipeline" dan tidak ada klaim kinerja.
- [x] T-35 `NFR-21`: respons riwayat dan anomali menyertakan `model_version` dan `analyzed_at`.

## Fase 4. API baca untuk dashboard dan traceability (M6, M7)

- [x] T-40 `GET /shipments/{id}/measurements`: rentang `measured_at`, berhalaman, urut `measured_at`, memuat `measured_at` dan `received_at` terpisah, `label` bernilai `null` bila belum dianalisis (FR-32, FR-33, NFR-11).
  - Selesai bila: data terlambat muncul di posisi kronologis yang benar; halaman 1 dengan banyak data tetap cepat (periksa rencana kueri memakai indeks `(shipment_id, measured_at)`).
- [x] T-41 `GET /shipments/{id}/anomalies` (FR-35) dan `GET /dashboard/summary` (FR-31, FR-36).
  - Selesai bila: "pengukuran terkini" memakai `measured_at` terbesar, bukan baris yang terakhir diterima; selisih `received_at - measured_at` dikembalikan sebagai indikator keterlambatan.
- [x] T-42 `GET /shipments/{id}/traceability` (FR-38, FR-39): riwayat lengkap, tetap tersedia setelah pengiriman `SELESAI`.
  - Selesai bila: nama pengemudi mengikuti keputusan D-09 per peran (NFR-10).
- [x] T-43 Laporan dan unduhan (FR-40, FR-41, prioritas rendah) **[tunggu D-11]**. Usulan: CSV.
- [x] T-44 Koordinat hanya dikembalikan bila ada dan valid (FR-37, prioritas rendah) **[tunggu D-22]**.

## Fase 5. Kalkulator es (M9) (dapat dikerjakan setelah T-11)

Baca `docs/ICE_CALCULATOR.md`.

- [x] T-50 `services/ice_calculator.py` (fungsi murni) dan `tests/test_ice_calculator.py` dengan kasus A sampai H (FR-42, FR-43).
- [x] T-51 `POST /ice-calculations` (FR-44, FR-45).
  - Selesai bila: validasi 422 dengan pesan sesuai SRS; `OVERLOAD` tetap 200; tidak ada tabel atau penulisan database; semua peran login bisa mengakses.

## Fase 6. Dashboard web **[tunggu D-19]**

Kode dashboard tidak ditulis agent sebelum pemilik dan teknologinya ditetapkan. Yang boleh dikerjakan dari sisi backend:

- [x] T-60 CORS terkonfigurasi lewat environment (`CORS_ORIGINS`), tanpa wildcard di konfigurasi produksi.
- [x] T-61 Ekspor OpenAPI (`/openapi.json`) dan pastikan `docs/API.md` selaras untuk front-end developer.
- [x] T-62 Folder `frontend/` terpisah, tidak mengimpor kode `app/`, bicara hanya lewat API. Halaman sesuai SDD bab 6: dashboard, riwayat pengiriman, log anomali, administrasi, kalkulator es. Label waktu selalu "diukur pada" dan "diterima server pada"; status `Normal` dan `Anomali` dengan teks, bukan warna saja (NFR-13); bahasa antarmuka Indonesia (NFR-14).
  - Desain ulang (A-28, A-29): tampilan mengikuti prototipe tim. Daftar kartu dengan indikator batas suhu, detail dengan grafik SVG dan kejadian bertulis, formulir pengiriman, laporan, pengaturan (pengguna, alat, riwayat aktivitas), panduan 9 langkah, dan Mode demo terhadap API sungguhan. Backend menambah `PUT /devices/{id}`, `GET /audit-logs`, `GET /shipments/{id}`, `GET /shipments/{id}/syncs`, dan parameter `status` pada ringkasan dashboard.

## Fase 7. Pengerasan dan penyerahan

- [x] T-70 Uji beban sederhana: 100 item per permintaan dan 10 perangkat aktif (NFR-01, NFR-03). Laporkan angka yang benar-benar terukur, bersama spesifikasi mesin.
- [x] T-71 Panduan deployment: proses API dan worker di server Linux, *reverse proxy* TLS (NFR-06), rahasia lewat environment (NFR-07), skrip backup database (NFR-18).
- [ ] T-72 Uji integrasi dengan perangkat nyata atau emulator dari tim perangkat keras: pastikan perangkat menandai data tersinkronisasi hanya dari `accepted` dan `duplicates`, dan mengirim ulang seluruh batch saat 503.
  - Persiapan selesai: klien referensi `tools/device_client.py` dengan 11 tes penyuntikan kegagalan, dan `docs/DEVICE_CONTRACT.md` sebagai kontrak dan daftar periksa. Tugas ini baru selesai setelah perangkat nyata atau emulator tim hardware lulus daftar itu.
- [x] T-73 Skenario demo: seed, simulator offline, data terlambat yang memicu *reprocessing*, tampilan "diukur" dan "diterima", kalkulator es.
- [x] T-74 Sinkronkan dokumen akhir: `docs/*` dan README di repository ini (SRS dan SDD di luar repository, belum disentuh) sesuai perilaku sistem yang sebenarnya berjalan.

## Catatan untuk agent

- Satu tugas, satu perubahan yang bisa ditinjau. Jangan menggabungkan T-20 dengan T-21 hanya karena berdekatan.
- Bila sebuah tugas ternyata butuh perubahan skema, buat revisi Alembic baru dan jelaskan dampaknya sebelum melanjutkan.
- Bila kriteria selesai tidak dapat dipenuhi karena keputusan terbuka, hentikan, tulis apa yang kurang, dan tanyakan pertanyaan yang spesifik.
