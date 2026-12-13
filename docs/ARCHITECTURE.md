# ARCHITECTURE

Acuan rancangan: SDD v1.1. Berkas ini menjelaskan bagaimana rancangan itu diwujudkan di repository. Kode di `backend/app/` adalah sumber kebenaran; bagian yang bertanda **[ada]** sudah ditulis dan diuji, **[rencana]** belum.

## 1. Gambaran

```
Perangkat IoT --HTTPS--> FastAPI (api) --> services --> PostgreSQL
                                              ^             ^
                                  worker deteksi (polling analysis_jobs)
Dashboard web --HTTPS--> FastAPI (api) --> services (baca) --+
```

Dua proses terpisah dari basis kode yang sama:
1. **API** (`uvicorn app.main:app`): menerima data, melayani dashboard.
2. **Worker deteksi** (`python -m app.worker`) **[ada]**: mengambil `analysis_jobs` berstatus `PENDING`, memproses, menyimpan hasil. Satu worker dulu (keputusan SDD 13).

Penerimaan data tidak menunggu deteksi. Itu yang membuat NFR-16 terpenuhi.

## 2. Pola desain

Layered architecture tiga lapis, service bergaya *transaction script*. Aturan impor ada di AGENTS.md bagian 3. Alasan singkat:

- Skala capstone: sembilan modul, satu tim kecil. *Repository* terpisah dan *dependency injection* berlapis menambah berkas tanpa menambah keamanan data.
- Idempotensi dan *job merging* bergantung pada fitur PostgreSQL (`ON CONFLICT`, *partial unique index*). Menyembunyikannya di balik antarmuka generik justru menyulitkan pembacaan.
- Batas transaksi harus terlihat jelas di satu tempat. Di sini batas itu ada di fungsi service.

## 3. Struktur folder target

```
smart-cold-chain/
  AGENTS.md  CLAUDE.md  README.md  TASKS.md
  docs/                    PRD, ARCHITECTURE, API, DECISIONS, ML_SPEC, ICE_CALCULATOR, DEMO, openapi.json
  backend/                 Python: API, worker, database, ML (perintah dijalankan dari sini)
    app/
      main.py                [ada] aplikasi FastAPI, router di /api/v1
      config.py              [ada] baca environment
      db.py                  [ada] engine, SessionLocal, get_session
      security.py            [ada] hash kredensial perangkat, hash kata sandi
      models.py              [ada] 10 tabel (9 tabel SDD + `user_sessions`)
      worker.py              [ada] titik masuk worker deteksi (`--once` untuk sekali jalan)
      schemas/               [ada: auth] Pydantic request/response per modul
      api/
        deps.py              [ada]    get_current_user, require_role
        measurements.py      [ada]    M4
        auth.py              [ada]    M1
        users.py             [ada]    M2
        shipments.py         [ada]    M3, M6, M7 (riwayat, anomali, traceability)
        devices.py           [ada]    M3
        dashboard.py         [ada]    M6
        ice_calculations.py  [ada]    M9
      services/
        validation.py        [ada]    validasi item pengukuran
        ingestion.py         [ada]    M4: receive_batch
        auth.py              [ada]    M1: login, get_user_by_token
        users.py             [ada]    M2
        shipments.py         [ada]    M3
        devices.py           [ada]    M3
        detection.py         [ada]    M5: drain, process_next, recover_stale_jobs
        dashboard.py         [ada]    M6: ringkasan pengiriman aktif
        history.py           [ada]    M6/M7: riwayat, anomali, traceability (hanya baca)
        reports.py           [ada]    M7: laporan CSV
        audit.py             [ada]    M8: audit.record, dipakai ingestion, auth, users
        ice_calculator.py    [ada]    M9, tanpa DB
      ml/
        features.py          [ada]    build_features, satu-satunya definisi fitur (konteks 2 pendahulu untuk trend_3)
        model.py             [ada]    DetectionModel.load/predict, versi dari metadata .json
    ml/                      skrip offline
      train.py  evaluate.py  synthetic.py  data.py  [ada]
      datasets/              (tidak masuk Git bila besar)
      models/                artefak .joblib dengan nomor versi
    migrations/              [ada] Alembic, revisi 0001
    tests/                   [ada] conftest, test_ingest
    tools/                   [ada] seed, simulator, demo, export_openapi, create_admin, loadtest, readbench, device_client
  frontend/                dashboard web (Vite, React, TypeScript); hanya bicara lewat API
```

Satu modul SDD, satu berkas di tiap lapis. Bila modul belum punya lapis tertentu (misalnya M9 tanpa tabel), lapis itu dilewati.

## 4. Peta modul SDD ke kode

| Modul | Fungsi | Berkas utama | Tabel |
|---|---|---|---|
| M1 Authentication | Login, token, peran | `services/auth.py`, `api/auth.py`, `api/deps.py` | `users`, `user_sessions` |
| M2 User Management | Kelola akun | `services/users.py` | `users`, `user_sessions` |
| M3 Shipment and Device | Pengiriman, perangkat, pemasangan | `services/shipments.py`, `services/devices.py` | `shipments`, `devices`, `shipment_devices` |
| M4 Data Ingestion | Terima, validasi, simpan, acknowledgment | `services/ingestion.py`, `services/validation.py` | `measurements`, `sync_logs`, `analysis_jobs` |
| M5 Anomaly Detection | Fitur, klasifikasi, reprocessing | `services/detection.py`, `app/ml/*`, `ml/*` | `detection_results`, `analysis_jobs` |
| M6 Dashboard | Ringkasan, grafik, log anomali | `services/dashboard.py` | baca `measurements`, `detection_results` |
| M7 Traceability | Riwayat per Shipment ID, laporan | `services/shipments.py` | baca semua tabel pengiriman |
| M8 Audit | Catat kejadian penting | `services/audit.py` | `audit_logs` |
| M9 Ice Calculator | Hitung kebutuhan es | `services/ice_calculator.py` | tidak ada |

## 5. Alur penerimaan data (M4) **[ada]**

`services/ingestion.receive_batch`:

1. Autentikasi perangkat (`X-Device-Key`, hash SHA-256, `hmac.compare_digest`; perangkat tak dikenal tetap dibandingkan dengan *dummy hash*). Gagal: `AuthError` (401) dan catatan audit.
2. Periksa relasi perangkat dan Shipment ID di `shipment_devices`. Tidak terkait: `RelationError` (403).
3. Batas batch (`MAX_BATCH_SIZE`, 100). Lebih: `BatchTooLarge` (413).
4. Validasi tiap item (`validation.validate_item`): item cacat ditolak per item dengan kode alasan, item lain tetap diproses.
5. Satu transaksi: sisipkan `sync_logs`; per item valid `INSERT ... ON CONFLICT ON CONSTRAINT uq_measurements_device_event DO NOTHING RETURNING id`; hitung `accepted`, `duplicates`, `rejected`; *upsert* `analysis_jobs`.
6. `COMMIT`, baru respons dikirim. Exception apa pun: `ROLLBACK` dan 503 (`IngestFailed`), tidak ada item yang diakui.

Aturan waktu: `received_at` ditetapkan sekali per permintaan di server. `measured_at` wajib ISO 8601 dengan zona waktu, dikonversi ke UTC. Di luar rentang `[attached_at, detached_at]` ditolak per item. Lebih dari `AHEAD_TOLERANCE_SECONDS` (300 detik) di depan waktu server disimpan dengan `time_flag = 'AHEAD'`. `event_id` sama dengan isi berbeda mempertahankan baris pertama dan menulis audit `event_id_conflict`.

## 6. *Job merging* dan pemrosesan ulang

`analysis_jobs` memiliki *partial unique index* `uq_analysis_jobs_pending` pada `(device_id, shipment_id) WHERE status = 'PENDING'`. Ingest memakai:

```sql
INSERT INTO analysis_jobs (device_id, shipment_id, from_measured_at, status) VALUES (...)
ON CONFLICT (device_id, shipment_id) WHERE status = 'PENDING'
DO UPDATE SET from_measured_at = LEAST(analysis_jobs.from_measured_at, EXCLUDED.from_measured_at)
```

Akibatnya data terlambat menarik `from_measured_at` mundur, dan satu worker memproses ulang dari titik itu. Batch yang semuanya duplikat tidak membuat job baru.

## 7. Alur worker deteksi (M5) **[ada]**

1. Ambil job `PENDING` tertua, ubah ke `RUNNING` (`SELECT ... FOR UPDATE SKIP LOCKED` agar aman bila worker bertambah).
2. Baca pengukuran sejak `from_measured_at` berurutan `measured_at`, ditambah `CONTEXT_POINTS` (2) pengukuran sebelumnya sebagai konteks `trend_3`. Hanya titik sejak `from_measured_at` yang disimpan hasilnya.
3. `FeatureBuilder` membentuk fitur; `DecisionTreeModel.predict` menghasilkan `NORMAL` atau `ANOMALI`.
4. *Upsert* ke `detection_results` pada `(measurement_id, model_version)` dalam satu transaksi. Menjalankan job dua kali tidak menghasilkan baris ganda.
5. Job menjadi `DONE`. Gagal: `FAILED` dengan `error_message` ringkas, penerimaan data tetap jalan. Job `RUNNING` yang melewati `JOB_TIMEOUT_SECONDS` dikembalikan ke `PENDING`; bila sudah ada job `PENDING` untuk pasangan yang sama, titik awalnya digabung dan job macet ditutup `FAILED`. Klaim job dikomit sebelum pemrosesan, sehingga data baru yang tiba selama job berjalan membuat job `PENDING` baru. Model dimuat sekali dari `MODEL_PATH`; bila gagal, setiap job menjadi `FAILED` dan dicoba memuat lagi pada job berikutnya.
6. Pengukuran pertama tanpa pendahulu mengikuti aturan FR-26 (keputusan D-07).

Interval polling kurang dari 1 menit (NFR-04).

## 8. Basis data

Sumber kebenaran: `app/models.py` dan `migrations/versions/`. Ringkasan constraint yang tidak boleh dilepas:

| Constraint | Fungsi |
|---|---|
| `uq_measurements_device_event` UNIQUE `(device_id, event_id)` | Idempotensi (FR-16) |
| `ix_measurements_shipment_measured` pada `(shipment_id, measured_at)` | Riwayat per pengiriman |
| `ix_measurements_device_measured` pada `(device_id, measured_at)` | Pembacaan oleh worker |
| `uq_shipment_devices_active_device` (parsial, `detached_at IS NULL`) | Satu perangkat aktif pada satu pengiriman |
| `uq_analysis_jobs_pending` (parsial, `status = 'PENDING'`) | Penggabungan job |
| `uq_detection_measurement_model` UNIQUE `(measurement_id, model_version)` | Hasil tidak ganda |
| `ck_sync_logs_total` | `accepted + duplicate + rejected = total` |
| CHECK label, status, peran, rentang humidity/lat/long | Integritas nilai |

Semua kolom waktu `TIMESTAMPTZ`. Perubahan skema selalu lewat revisi Alembic baru.

## 9. Autentikasi **[ada]**

- Perangkat: header `X-Device-Key`. Kredensial dibuat saat registrasi perangkat dan ditampilkan sekali.
- Pengguna: login dengan username dan kata sandi (scrypt). Server menerbitkan token acak buram; yang disimpan hanya hash SHA-256 di `user_sessions` (A-10). Tiap permintaan mencari hash token, memeriksa `expires_at` dan `users.is_active`.
- Otorisasi: dependency `require_role(...)` di `api/deps.py`; matriks peran ada di `docs/API.md`.

## 10. Konfigurasi

Semua lewat environment (`app/config.py`): `DATABASE_URL`, `MAX_BATCH_SIZE`, `AHEAD_TOLERANCE_SECONDS`, `TOKEN_TTL_HOURS`, `MODEL_PATH`, `WORKER_POLL_SECONDS`, `JOB_TIMEOUT_SECONDS`, `CORS_ORIGINS`. Variabel baru harus ditambahkan ke `.env.example` dan README pada commit yang sama.

## 11. Deployment

Target prototipe: satu server Linux (NFR-24) berisi PostgreSQL, proses API di belakang *reverse proxy* ber-TLS (NFR-06), dan satu proses worker. Docker Compose di repository hanya untuk pengembangan lokal (PostgreSQL). Backup berkala database (NFR-18), frekuensi ditetapkan tim.
