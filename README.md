# Smart Cold Chain Monitoring

Sisi Informatika dari proyek capstone **Smart Cold Chain Monitoring** (Computing Project, Kelompok 4, Telkom University Surabaya). Repository ini berisi backend (API penerima data sensor, database PostgreSQL, deteksi anomali suhu) di `backend/` dan dashboard web di `frontend/`.

Masalah yang ditangani: kapal dan armada sering melewati area tanpa jaringan, sehingga data sensor baru sampai ke server setelah koneksi pulih, sering dalam *batch* besar dan tidak berurutan. Sistem ini menyimpan waktu pengukuran dan waktu penerimaan secara terpisah, mencegah data ganda saat perangkat mengirim ulang, lalu menandai tiap pengukuran sebagai `Normal` atau `Anomali`.

## Status

| Bagian | Status |
|---|---|
| Skema database (10 tabel) dan migrasi | Selesai |
| Penerimaan data (`POST /api/v1/measurements`), deduplikasi, acknowledgment setelah COMMIT | Selesai |
| Login, pengguna, peran, perangkat, pengiriman, traceability | Selesai |
| Deteksi anomali: worker, antrean job, analisis ulang saat data terlambat | Selesai; model hanya dilatih dari data sintetis untuk menguji pipeline |
| Dashboard API, riwayat, log anomali, koordinat, laporan CSV | Selesai |
| Kalkulator es | Selesai; parameter wadah masih asumsi |
| Spesifikasi OpenAPI dan CORS | Selesai |
| Dashboard web (`frontend/`) | Selesai untuk semua halaman; 15 tes unit dan 11 tes end-to-end Playwright ([frontend/e2e/README.md](frontend/e2e/README.md)). Peta GPS belum tercakup tes end-to-end |
| Panduan deployment ([docs/DEPLOYMENT.md](docs/DEPLOYMENT.md)) | Selesai; skrip cadangan dan nginx diuji, urutan di server Linux belum |
| Uji beban ([docs/LOAD_TEST.md](docs/LOAD_TEST.md)) | Selesai di satu mesin; belum di server tujuan |
| Uji dengan perangkat nyata (T-72) | Belum; klien referensi dan kontrak sudah siap ([docs/DEVICE_CONTRACT.md](docs/DEVICE_CONTRACT.md)) |

Jumlah tes backend dan frontend bisa dilihat dengan menjalankan `pytest` (dari `backend/`) dan `npm test` (dari `frontend/`).

Rincian dan urutan kerja: [TASKS.md](TASKS.md).

## Cakupan

Termasuk: penerimaan data tunggal dan batch, validasi, deduplikasi, acknowledgment per item, deteksi anomali suhu dengan Decision Tree (hanya `Normal` atau `Anomali`), histori per Shipment ID, kalkulator kebutuhan es.

Tidak termasuk: estimasi sisa masa simpan, klasifikasi `Normal`/`Peringatan`/`Kritis`, *alert* *real-time* saat perangkat offline, kontrol pendingin, firmware, pembayaran dan ERP. Server tidak bisa melihat apa pun saat perangkat offline; data baru terlihat setelah dikirim.

## Teknologi

Python 3.11+, FastAPI, SQLAlchemy 2, Alembic, Pydantic v2, PostgreSQL 16, pytest. scikit-learn untuk Decision Tree. Dashboard: Vite, React 18, TypeScript.

PostgreSQL dipilih, bukan SQLite, karena idempotensi memakai `INSERT ... ON CONFLICT` dan *partial unique index*.

## Prasyarat

- Python 3.11 atau lebih baru
- Docker dan Docker Compose (untuk PostgreSQL lokal)
- Git

## Memulai

```bash
# 1. Ambil kode dan buat lingkungan Python (semua perintah backend dari folder backend/)
git clone <url-repository> smart-cold-chain
cd smart-cold-chain/backend
python -m venv .venv
source .venv/bin/activate            # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -e ".[dev]"

# 2. Jalankan PostgreSQL (membuat database coldchain dan coldchain_test)
docker compose up -d

# 3. Konfigurasi
cp .env.example .env
export DATABASE_URL=postgresql+psycopg://coldchain:coldchain@localhost:5432/coldchain
# Windows PowerShell: $env:DATABASE_URL = "postgresql+psycopg://coldchain:coldchain@localhost:5432/coldchain"

# 4. Buat tabel
alembic upgrade head

# 5. Data awal: admin, satu pengiriman, satu perangkat
python -m tools.seed
#   Catat "kredensial" yang tampil. Nilainya hanya muncul sekali.

# 6. Jalankan API
uvicorn app.main:app --reload
#   Dokumentasi interaktif: http://localhost:8000/docs
```

Catatan: aplikasi tidak membaca `.env` secara otomatis (berkasnya `backend/.env`). Muat dengan `set -a; source .env; set +a` atau ekspor variabelnya seperti di atas.

## Simulasi perangkat offline

Dengan API berjalan dan kredensial dari langkah seed:

```bash
python -m tools.simulator --device IOT-001 --shipment SHP-2026-001 --key <kredensial>
```

Simulator membuat 250 pengukuran dalam beberapa jam terakhir, mengacak urutannya, memecahnya per 100 item, menyisipkan 2 item cacat, lalu mengirim ulang batch pertama. Keluaran pada pengujian lokal:

```
kirim 1: 100 item -> diterima 98, duplikat 0, ditolak 2
kirim 2: 100 item -> diterima 100, duplikat 0, ditolak 0
kirim 3: 50 item -> diterima 50, duplikat 0, ditolak 0
kirim 4: 100 item -> diterima 0, duplikat 98, ditolak 2
```

Hasil di database: 248 baris pengukuran, 4 catatan sinkronisasi, dan 1 `analysis_jobs` berstatus `PENDING` dengan `from_measured_at` di pengukuran paling awal.

Opsi lain: `--count`, `--batch`, `--seed`, `--url` (lihat `--help`).

Skenario demo end to end (offline, data terlambat, pemrosesan ulang, dashboard, kalkulator es): [docs/DEMO.md](docs/DEMO.md).

## Contoh request manual

```bash
curl -X POST http://localhost:8000/api/v1/measurements \
  -H "Content-Type: application/json" \
  -H "X-Device-Key: <kredensial>" \
  -d '{
    "device_id": "IOT-001",
    "shipment_id": "SHP-2026-001",
    "measurements": [
      {"event_id": "EVT-1", "measured_at": "2026-12-02T10:00:00+07:00", "temperature": 3.2, "humidity": 75.4}
    ]
  }'
```

Respons berisi `accepted`, `duplicates`, dan `rejected` per item. `measured_at` wajib memakai zona waktu. Kontrak lengkap: [docs/API.md](docs/API.md).

## Spesifikasi OpenAPI untuk front-end

`docs/openapi.json` (di akar repository) adalah spesifikasi mesin-terbaca yang bisa dipakai pembangkit klien. Setelah mengubah endpoint atau skema, buat ulang dari folder `backend/`:

```bash
python -m tools.export_openapi
```

Tes `backend/tests/test_api_docs.py` gagal bila berkas itu atau indeks endpoint di `docs/API.md` tidak sinkron dengan kode.

## Pengujian

Dari folder `backend/`:

```bash
pytest
```

Tes berjalan di database `coldchain_test` pada PostgreSQL asli dan membangun ulang skema lewat Alembic di awal sesi. Cakupan saat ini: data valid, batch sebagian valid, kirim ulang, urutan acak, data terlambat, batas batch, autentikasi dan otorisasi perangkat, kegagalan transaksi, dan retry paralel.

## Konfigurasi

| Variabel | Default | Fungsi |
|---|---|---|
| `DATABASE_URL` | `postgresql+psycopg://coldchain:coldchain@localhost:5432/coldchain` | Koneksi database aplikasi |
| `TEST_DATABASE_URL` | database `coldchain_test` lokal | Koneksi database tes |
| `MAX_BATCH_SIZE` | `100` | Maksimum item per permintaan (413 bila lebih) |
| `AHEAD_TOLERANCE_SECONDS` | `300` | Toleransi `measured_at` di depan waktu server sebelum diberi `time_flag = AHEAD` |
| `TOKEN_TTL_HOURS` | `12` | Masa berlaku token login pengguna |
| `MODEL_PATH` | `ml/models/current.joblib` | Artefak model Decision Tree (metadata `.json` di sebelahnya) |
| `WORKER_POLL_SECONDS` | `10` | Interval polling worker deteksi (NFR-04: di bawah 60 detik) |
| `JOB_TIMEOUT_SECONDS` | `600` | Job `RUNNING` lebih lama dari ini dikembalikan ke `PENDING` |
| `CORS_ORIGINS` | kosong | Origin dashboard yang boleh memanggil API dari browser, dipisah koma (mis. `http://localhost:5173`). Kosong berarti CORS mati. Wildcard `*` dan origin salah bentuk membuat aplikasi gagal start |

Jangan memasukkan rahasia ke Git. Nilai pada `.env.example` hanya untuk pengembangan lokal.

## Struktur folder

```
backend/        API, worker, database, ML (Python); semua perintah Python dijalankan dari sini
  app/            API, service, model, keamanan
    api/            router tipis
    services/       logika bisnis dan batas transaksi
    schemas/        model request/response
    ml/             fitur dan pemuat model untuk inferensi
  ml/             skrip pelatihan dan evaluasi offline
  migrations/     revisi Alembic
  tests/          tes otomatis, PostgreSQL asli
  tools/          seed, simulator, demo, export_openapi, create_admin, loadtest, readbench, device_client
deploy/         contoh systemd, nginx, dan skrip cadangan untuk server
frontend/       dashboard web (Vite, React, TypeScript); bicara ke backend hanya lewat API
docs/           PRD, arsitektur, API, keputusan, spesifikasi ML, kalkulator es, openapi.json
```

Aturan lapisan dan arah dependensi: [AGENTS.md](AGENTS.md) bagian 3.

## Menjalankan dashboard

Butuh Node.js 20 atau lebih baru dan backend yang sedang berjalan di `localhost:8000` (lihat langkah di atas).

```bash
cd frontend
cp .env.example .env     # opsional; bawaan meneruskan /api ke localhost:8000
npm install
npm run dev              # http://localhost:5173
npm test                 # tes unit dan komponen
npm run build            # pemeriksaan tipe dan build produksi
```

Bila `docs/openapi.json` berubah, bangkitkan ulang tipe dengan `npm run gen:api`. Halaman: dashboard, pengiriman, riwayat dan grafik, peta, log anomali, kalkulator es, dan administrasi (khusus Administrator). Rincian di [frontend/README.md](frontend/README.md).

## Dokumentasi

| Berkas | Isi |
|---|---|
| [AGENTS.md](AGENTS.md) | Aturan kerja untuk agent dan kontributor: batasan, pola, folder, tes, gaya |
| [docs/PRD.md](docs/PRD.md) | Masalah, tujuan, pengguna, cakupan, ukuran keberhasilan |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Struktur kode, alur ingest dan worker, constraint database |
| [docs/LOAD_TEST.md](docs/LOAD_TEST.md) | Hasil uji beban penerimaan data beserta spesifikasi dan batasannya |
| [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) | Deploy ke server Linux: layanan, TLS, rahasia, cadangan |
| [docs/API.md](docs/API.md) | Kontrak endpoint dan perilaku acknowledgment |
| [docs/DEVICE_CONTRACT.md](docs/DEVICE_CONTRACT.md) | Kontrak untuk tim perangkat keras: cara mengirim, membaca balasan, dan mencoba ulang |
| [docs/LEMBAR_KEPUTUSAN.md](docs/LEMBAR_KEPUTUSAN.md) | Ringkasan satu halaman untuk rapat tim: keputusan yang perlu dikonfirmasi dan pertanyaan untuk tim lain |
| [docs/DECISIONS.md](docs/DECISIONS.md) | Keputusan yang sudah ditetapkan dan yang masih terbuka |
| [docs/ML_SPEC.md](docs/ML_SPEC.md) | Spesifikasi deteksi anomali, label, fitur, evaluasi |
| [docs/ICE_CALCULATOR.md](docs/ICE_CALCULATOR.md) | Rumus, parameter, dan kasus uji kalkulator es |
| [TASKS.md](TASKS.md) | Backlog bertahap dengan kriteria selesai |

## Bekerja dengan agent di VS Code

1. Buka folder repository di VS Code. Agent membaca `AGENTS.md` (Claude Code lewat `CLAUDE.md`, Copilot lewat `.github/copilot-instructions.md`; keduanya hanya menunjuk ke `AGENTS.md`).
2. Beri satu tugas per sesi, rujuk kodenya. Contoh: "Kerjakan T-10 dan T-11 di TASKS.md."
3. Minta agent menjalankan `pytest` dan melaporkan jumlah lulus dan gagal apa adanya.
4. Tinjau diff sebelum menyimpan. Agent tidak melakukan `commit` kecuali diminta.
5. Bila agent menemukan keputusan yang belum final (lihat `docs/DECISIONS.md`), ia harus bertanya, bukan memilih sendiri.

## Aturan data singkat

- `measured_at` (waktu sensor) dan `received_at` (waktu server) selalu terpisah.
- Pengukuran unik menurut `(device_id, event_id)`; kirim ulang tidak membuat data ganda.
- Acknowledgment hanya setelah transaksi berhasil. Gagal berarti 503 dan seluruh batch dikirim ulang.
- Histori dan pemrosesan berurutan menurut `measured_at`.
- Data terlambat menarik `from_measured_at` pada job analisis ke titik paling awal sehingga hasil terdampak dihitung ulang.

## Pemecahan masalah

| Gejala | Penyebab umum | Tindakan |
|---|---|---|
| `connection refused` ke PostgreSQL | Container belum jalan | `docker compose up -d`, lalu `docker compose ps` |
| `ModuleNotFoundError: app` saat `alembic` | Dijalankan dari luar akar repository | Jalankan dari folder `backend/` (berisi `alembic.ini`) |
| 401 pada simulator | Kredensial salah atau perangkat belum di-seed | Seed ulang dengan `--device` baru; kredensial lama tidak dapat ditampilkan lagi |
| `Perangkat IOT-001 sudah ada` saat seed | Seed sudah pernah dijalankan | Pakai `--device` dan `--shipment` lain |
| Tes gagal karena database tidak ada | Volume Postgres dibuat sebelum skrip init berjalan | Buat manual: `docker compose exec db psql -U coldchain -c "CREATE DATABASE coldchain_test"` |

## Keterbatasan yang diketahui

- Model deteksi dilatih dari data sintetis dan hanya membuktikan pipeline berjalan. Label nyata belum ada (metode: aturan suhu dari Teknik Logistik, A-26; angka batasnya menunggu D-14), jadi tidak ada angka kinerja yang dilaporkan dan hasilnya tidak boleh dianggap akurat.
- Protokol perangkat HTTPS REST (A-19) dan koordinat GPS opsional (A-25) belum dikonfirmasi tim perangkat keras; frekuensi baca sensor dan kapasitas buffer (D-21) belum ada.
- Parameter kalkulator es berasal dari tim Teknik Logistik dan sebagian masih asumsi (D-16).
- Token login tidak punya *logout* di sisi server dan tidak bisa di-*refresh*; setelah kedaluwarsa pengguna login ulang.
- Uji beban baru dijalankan di satu laptop (klien dan server serumah), belum di server tujuan; belum ada uji dengan perangkat nyata. Panduan deployment belum dicoba di server Linux sungguhan.
- Dashboard belum punya tes end-to-end otomatis.
- Endpoint traceability masih mengembalikan seluruh pengukuran sekaligus (15 MB untuk 40.000 baris); lihat `docs/LOAD_TEST.md`.
- Beberapa keputusan masih terbuka di `docs/DECISIONS.md`, antara lain D-14 (angka batas suhu per komoditas), D-16 dan D-17 (kalkulator), dan D-21. Keputusan A-17 sampai A-26 dipilih satu orang dan menunggu konfirmasi tim (`docs/LEMBAR_KEPUTUSAN.md`).

## Lisensi dan kepemilikan

Proyek akademik, Computing Project Kelompok 4, Telkom University Surabaya. Lisensi belum ditetapkan.
