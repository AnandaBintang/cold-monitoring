# Smart Cold Chain Monitoring

Proyek capstone Kelompok 4, Telkom University Surabaya. Repository ini adalah bagian Informatika: server yang menerima data sensor suhu dari perangkat di kapal atau truk pendingin, menyimpannya, menandai pengukuran yang janggal, dan menampilkannya di dashboard web.

Latar masalahnya: kendaraan sering melewati daerah tanpa sinyal, jadi data baru sampai ke server setelah koneksi pulih, kadang sekaligus banyak dan tidak berurutan. Karena itu server menyimpan waktu pengukuran dan waktu penerimaan secara terpisah, mengabaikan data ganda kalau perangkat mengirim ulang, dan menandai tiap pengukuran sebagai `Normal` atau `Anomali`.

Isi repository:

- `backend/` API (FastAPI), database PostgreSQL, worker deteksi anomali
- `frontend/` dashboard web (React)
- `deploy/` contoh konfigurasi server (systemd, nginx, cadangan)
- `docs/` dokumentasi

## Status

Fitur utamanya sudah jalan dari ujung ke ujung: penerimaan data, deteksi, dashboard, kalkulator es, dan laporan CSV. Yang belum:

- Model deteksi masih dilatih dari data sintetis, jadi hanya membuktikan alurnya jalan. Hasilnya belum boleh dianggap akurat. Data berlabel dan batas suhu per komoditas masih menunggu tim Teknik Logistik.
- Belum diuji dengan perangkat sungguhan.
- Panduan deployment belum dicoba di server Linux sungguhan, dan uji beban baru dilakukan di satu laptop.
- Beberapa keputusan masih menunggu konfirmasi tim, lihat `docs/LEMBAR_KEPUTUSAN.md`.

Daftar tugas ada di [TASKS.md](TASKS.md).

## Yang tidak dikerjakan

Estimasi sisa masa simpan, status tiga tingkat (Normal/Peringatan/Kritis), notifikasi real-time, kontrol pendingin, firmware, dan integrasi pembayaran atau ERP. Server juga tidak bisa melihat apa pun selama perangkat offline; data baru terlihat setelah dikirim.

## Yang dibutuhkan

- Python 3.11 atau lebih baru
- Node.js 20 atau lebih baru (untuk dashboard)
- Docker, untuk PostgreSQL lokal

## Menjalankan backend

Semua perintah Python dijalankan dari folder `backend/`.

```bash
cd backend
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\Activate.ps1
pip install -e ".[dev]"

docker compose up -d             # PostgreSQL, membuat database coldchain dan coldchain_test

cp .env.example .env
export DATABASE_URL=postgresql+psycopg://coldchain:coldchain@localhost:5432/coldchain

alembic upgrade head             # buat tabel
python -m tools.seed             # admin, satu pengiriman, satu perangkat
uvicorn app.main:app --reload
```

`tools.seed` mencetak kredensial perangkat, dan hanya sekali. Catat. Password admin bawaan dari seed adalah `ganti-saya`; ini hanya untuk pengembangan.

Aplikasi tidak membaca `.env` sendiri, jadi muat dengan `set -a; source .env; set +a` atau `export` seperti di atas. Dokumentasi API interaktif ada di http://localhost:8000/docs.

Untuk deteksi anomali, worker dijalankan terpisah dan butuh model di `MODEL_PATH`. Cara membuat model demo ada di [docs/DEMO.md](docs/DEMO.md).

## Menjalankan dashboard

Backend harus sudah jalan di `localhost:8000`.

```bash
cd frontend
npm install
npm run dev                      # http://localhost:5173
```

Perintah lain: `npm test` (tes unit), `npm run build`, `npm run test:e2e` (Playwright, butuh persiapan, lihat [frontend/e2e/README.md](frontend/e2e/README.md)), dan `npm run gen:api` untuk membangkitkan ulang tipe dari `docs/openapi.json`. Lebih lengkap di [frontend/README.md](frontend/README.md).

## Mencoba tanpa perangkat

Simulator membuat data seolah perangkat offline lalu mengirimnya sekaligus, acak urutan, dengan sebagian item cacat dan satu batch dikirim ulang:

```bash
python -m tools.simulator --device IOT-001 --shipment SHP-2026-001 --key <kredensial>
```

Skenario demo yang lebih lengkap (data terlambat, pemrosesan ulang, dashboard, kalkulator) ada di [docs/DEMO.md](docs/DEMO.md).

Request manual:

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

Balasannya memuat `accepted`, `duplicates`, dan `rejected` per item. `measured_at` wajib menyertakan zona waktu. Kontrak lengkap di [docs/API.md](docs/API.md).

## Tes

```bash
cd backend
pytest
```

Tes memakai PostgreSQL sungguhan (database `coldchain_test`) dan membangun ulang skema lewat Alembic di awal. SQLite tidak dipakai karena deduplikasi bergantung pada `INSERT ... ON CONFLICT` dan *partial unique index*.

## Konfigurasi

Lewat environment variable. Contoh lengkap ada di `backend/.env.example`.

| Variabel | Bawaan | Fungsi |
|---|---|---|
| `DATABASE_URL` | database `coldchain` lokal | Koneksi database aplikasi |
| `TEST_DATABASE_URL` | database `coldchain_test` lokal | Koneksi database tes |
| `MAX_BATCH_SIZE` | `100` | Maksimum item per permintaan |
| `AHEAD_TOLERANCE_SECONDS` | `300` | Toleransi waktu ukur yang lebih maju dari jam server |
| `TOKEN_TTL_HOURS` | `12` | Masa berlaku token login |
| `MODEL_PATH` | `ml/models/current.joblib` | Berkas model Decision Tree |
| `WORKER_POLL_SECONDS` | `10` | Seberapa sering worker mengecek antrean |
| `JOB_TIMEOUT_SECONDS` | `600` | Job yang tersangkut lebih lama dari ini dikembalikan ke antrean |
| `CORS_ORIGINS` | kosong | Origin dashboard yang boleh memanggil API, dipisah koma. Kosong berarti CORS mati |
| `REPORT_TIMEZONE` | `Asia/Jakarta` | Zona waktu di laporan CSV |

Jangan memasukkan rahasia ke Git.

## Aturan data

- `measured_at` (waktu sensor) dan `received_at` (waktu server) selalu terpisah.
- Pengukuran unik menurut `(device_id, event_id)`, jadi kirim ulang tidak membuat data ganda.
- Server baru membalas sukses setelah data benar-benar tersimpan. Kalau gagal, balasannya 503 dan perangkat mengirim ulang seluruh batch.
- Riwayat dan pemrosesan selalu berurutan menurut `measured_at`. Data terlambat memicu analisis ulang dari titik paling awalnya.

## Dokumentasi

| Berkas | Isi |
|---|---|
| [docs/PRD.md](docs/PRD.md) | Masalah, tujuan, pengguna, cakupan |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Struktur kode dan alur data |
| [docs/API.md](docs/API.md) | Kontrak endpoint |
| [docs/DEVICE_CONTRACT.md](docs/DEVICE_CONTRACT.md) | Panduan untuk tim perangkat keras |
| [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) | Deploy ke server Linux |
| [docs/LOAD_TEST.md](docs/LOAD_TEST.md) | Hasil uji beban dan batasannya |
| [docs/DECISIONS.md](docs/DECISIONS.md) | Keputusan yang sudah dan belum ditetapkan |
| [docs/LEMBAR_KEPUTUSAN.md](docs/LEMBAR_KEPUTUSAN.md) | Ringkasan untuk rapat tim |
| [docs/ML_SPEC.md](docs/ML_SPEC.md) | Spesifikasi deteksi anomali |
| [docs/ICE_CALCULATOR.md](docs/ICE_CALCULATOR.md) | Rumus dan kasus uji kalkulator es |
| [AGENTS.md](AGENTS.md) | Aturan kerja untuk kontributor dan agent AI |

## Kalau ada masalah

| Gejala | Penyebab umum | Solusi |
|---|---|---|
| `connection refused` ke PostgreSQL | Container belum jalan | `docker compose up -d` |
| `ModuleNotFoundError: app` saat `alembic` | Dijalankan bukan dari `backend/` | Pindah ke folder `backend/` |
| 401 dari simulator | Kredensial salah | Seed ulang dengan `--device` baru; kredensial lama tidak bisa ditampilkan lagi |
| `Perangkat IOT-001 sudah ada` | Seed sudah pernah jalan | Pakai `--device` dan `--shipment` lain |
| Tes gagal karena database tidak ada | Volume Postgres dibuat sebelum skrip init jalan | `docker compose exec db psql -U coldchain -c "CREATE DATABASE coldchain_test"` |

## Lisensi

Proyek akademik, Computing Project Kelompok 4, Telkom University Surabaya. Lisensi belum ditetapkan.
