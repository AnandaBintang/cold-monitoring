# Panduan deployment

Untuk satu server Linux (Debian atau Ubuntu) yang menjalankan API, *worker* deteksi, PostgreSQL, dan *reverse proxy* nginx dengan TLS. Memenuhi NFR-06 (HTTPS), NFR-07 (rahasia di luar kode), dan NFR-18 (cadangan).

Berkas pendukung ada di folder `deploy/`. Bagian 12 menyebut apa yang sudah diuji dan apa yang belum.

## 1. Gambaran

```
perangkat IoT, browser
        | HTTPS 443
      nginx  -- melayani frontend/dist (berkas statis)
        | /api/  ke 127.0.0.1:8000
   uvicorn (API, 2 proses)         worker deteksi (1 proses)
        \                          /
          PostgreSQL 16 (hanya localhost)
```

Hanya nginx yang terbuka ke internet. API, worker, dan database hanya mendengar di *loopback*.

## 2. Prasyarat

- Server Linux dengan akses `sudo`, nama domain yang mengarah ke server, port 80 dan 443 terbuka.
- Paket: `postgresql-16`, `python3.11` dengan `python3.11-venv`, `nginx`, `git`. Node.js 20 atau lebih baru hanya dibutuhkan untuk membangun dashboard dan boleh di komputer lain.
- Jam server sinkron (`timedatectl` menunjukkan `System clock synchronized: yes`). Waktu penerimaan memakai jam server.

## 3. Database

Buat peran dan database dengan kata sandi acak yang kuat (jangan memakai `coldchain` dari `docker-compose.yml`, itu khusus pengembangan):

```bash
sudo -u postgres psql <<'SQL'
CREATE ROLE coldchain LOGIN PASSWORD 'GANTI-DENGAN-KATA-SANDI-ACAK';
CREATE DATABASE coldchain OWNER coldchain;
SQL
```

Biarkan PostgreSQL mendengar hanya di `localhost` (bawaan paket Debian). Jangan membuka port 5432 ke jaringan.

## 4. Kode dan lingkungan Python

```bash
sudo useradd --system --home /opt/coldchain --shell /usr/sbin/nologin coldchain
sudo git clone <alamat-repository> /opt/coldchain
sudo chown -R coldchain:coldchain /opt/coldchain
sudo -u coldchain python3.11 -m venv /opt/coldchain/backend/.venv
sudo -u coldchain /opt/coldchain/backend/.venv/bin/pip install /opt/coldchain/backend
```

Memasang tanpa `-e` dan tanpa `[dev]` cukup untuk produksi. Paket terpasang hanya memuat `app` dan `ml`; `alembic`, `tools`, dan `migrations` dipakai dari folder `backend`, jadi perintah di bagian 6 dan 7 harus dijalankan dari sana.

## 5. Rahasia dan konfigurasi (NFR-07)

Semua konfigurasi lewat *environment*, tidak ada di kode. Simpan di luar folder kode dan batasi aksesnya:

```bash
sudo install -d -m 750 -o root -g coldchain /etc/coldchain
sudo install -m 640 -o root -g coldchain /opt/coldchain/backend/.env.example /etc/coldchain/backend.env
sudoedit /etc/coldchain/backend.env
```

Format berkas ini adalah `KUNCI=nilai` per baris, tanpa `export` dan tanpa tanda kutip. Yang wajib diubah:

| Variabel | Nilai untuk produksi |
|---|---|
| `DATABASE_URL` | `postgresql+psycopg://coldchain:<kata-sandi>@localhost:5432/coldchain` |
| `MODEL_PATH` | Lokasi artefak model, mis. `/opt/coldchain/backend/ml/models/current.joblib` (bagian 7) |
| `CORS_ORIGINS` | Kosongkan bila dashboard dan API satu domain (konfigurasi nginx di bawah) |
| `REPORT_TIMEZONE` | Zona waktu laporan CSV, bawaan `Asia/Jakarta` |
| `TEST_DATABASE_URL` | Hapus baris ini; hanya untuk pengembangan |

Variabel lain (`MAX_BATCH_SIZE`, `TOKEN_TTL_HOURS`, `WORKER_POLL_SECONDS`, dan seterusnya) boleh dibiarkan bawaan. Jangan memasukkan berkas ini ke Git.

## 6. Migrasi dan akun Administrator pertama

```bash
cd /opt/coldchain/backend
sudo -u coldchain bash -c 'set -a; . /etc/coldchain/backend.env; set +a; .venv/bin/alembic upgrade head'
sudo -u coldchain bash -c 'set -a; . /etc/coldchain/backend.env; set +a; .venv/bin/python -m tools.create_admin --username admin --full-name "Nama Lengkap"'
```

Perintah kedua meminta kata sandi lewat *prompt* (minimal 8 karakter). **Jangan memakai `tools.seed` di server sungguhan**: ia membuat admin dengan kata sandi bawaan `ganti-saya` dan data demo.

Setelah masuk ke dashboard, buat akun Operator dan Manajer lewat halaman Pengaturan, lalu daftarkan perangkat. Kredensial perangkat hanya tampil sekali saat registrasi.

## 7. Model deteksi

Worker membutuhkan artefak model di `MODEL_PATH` (berkas `.joblib` dan `.json` pendampingnya). Berkas ini tidak ada di Git. Tanpa model, worker mencatat galat di setiap putaran dan semua pengukuran tetap berstatus "Belum dianalisis".

**Satu-satunya model yang tersedia saat ini dilatih dari data sintetis** (`backend/ml/README.md`) dan hanya membuktikan pipeline berjalan. Jangan menyajikan hasilnya sebagai deteksi yang akurat sampai model dilatih dari data berlabel nyata (D-20). Untuk percobaan di server uji:

```bash
cd /opt/coldchain/backend
sudo -u coldchain .venv/bin/python -m ml.synthetic --out ml/datasets/synthetic_v1.csv --shipments 6 --seed 42
sudo -u coldchain .venv/bin/python -m ml.train --dataset ml/datasets/synthetic_v1.csv --version synthetic-v1
```

Lalu arahkan `MODEL_PATH` ke `ml/models/dt-synthetic-v1.joblib`.

## 8. Layanan systemd

```bash
sudo cp /opt/coldchain/deploy/coldchain-{api,worker}.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now coldchain-api coldchain-worker
systemctl status coldchain-api coldchain-worker
journalctl -u coldchain-worker -f
```

Hanya satu *worker* yang boleh berjalan (D-13). API berjalan dengan 2 proses; naikkan `--workers` di berkas layanan bila CPU server mencukupi. Keduanya hidup ulang otomatis bila berhenti.

## 9. Dashboard

Di komputer mana pun yang punya Node.js 20 atau lebih baru:

```bash
cd frontend && npm ci && npm run build
```

Salin isi `frontend/dist/` ke `/opt/coldchain/frontend/dist/` di server. Biarkan `VITE_API_URL` kosong: dashboard memanggil `/api/...` di domain yang sama.

## 10. nginx dan TLS (NFR-06)

1. Dapatkan sertifikat, mis. dengan Let's Encrypt: `sudo apt install certbot` lalu `sudo certbot certonly --webroot -w /var/www/html -d cold.example.id` (atau pakai sertifikat dari CA institusi).
2. Salin `deploy/nginx.conf` ke `/etc/nginx/conf.d/coldchain.conf`, ganti `cold.example.id` dan path sertifikat.
3. `sudo nginx -t && sudo systemctl reload nginx`.

Konfigurasi ini meneruskan hanya `/api/`, jadi halaman `/docs` dan `/openapi.json` dari FastAPI tidak terjangkau dari luar. Perangkat IoT mengirim ke `https://cold.example.id/api/v1/measurements`.

## 11. Cadangan dan pemulihan (NFR-18)

`deploy/backup.sh` membuat dump format custom, memeriksa bahwa dump bisa dibaca, menyimpannya dengan izin 600, dan menghapus cadangan lebih tua dari `RETENTION_DAYS` (bawaan 14). Jalankan harian lewat *timer*:

```bash
sudo install -d -m 700 -o coldchain -g coldchain /var/backups/coldchain
sudo cp /opt/coldchain/deploy/coldchain-backup.{service,timer} /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now coldchain-backup.timer
sudo systemctl start coldchain-backup.service      # uji sekali sekarang
ls -l /var/backups/coldchain
```

`pg_dump` harus berversi sama dengan server (paket `postgresql-client-16`). Versi klien yang lebih baru menghasilkan dump yang ditolak server lama.

**Cadangan yang belum pernah dipulihkan belum bisa dipercaya.** Uji pemulihan ke database sementara, tiap kali setelah mengubah prosedur dan secara berkala:

```bash
sudo -u postgres createdb coldchain_restore
sudo -u postgres pg_restore --no-owner -d coldchain_restore /var/backups/coldchain/<berkas>.dump
sudo -u postgres psql -d coldchain_restore -c "select count(*) from measurements"
sudo -u postgres dropdb coldchain_restore
```

Salin juga folder cadangan ke mesin lain: cadangan di server yang sama ikut hilang bila diskinya rusak.

Untuk memulihkan produksi: hentikan `coldchain-api` dan `coldchain-worker`, buat ulang database kosong, `pg_restore` ke database itu, lalu nyalakan lagi layanan.

## 12. Cek setelah deploy

```bash
curl -sI https://cold.example.id/ | head -1                       # 200
curl -s -o /dev/null -w '%{http_code}\n' https://cold.example.id/api/v1/dashboard/summary   # 401, artinya API hidup dan menuntut login
curl -s -o /dev/null -w '%{http_code}\n' https://cold.example.id/docs                         # tidak boleh menampilkan dokumentasi API
```

Lalu: masuk sebagai Administrator, daftarkan satu perangkat, kirim satu pengukuran dengan `X-Device-Key`, dan pastikan statusnya berubah dari "Sedang diperiksa" menjadi "Aman" atau "Perlu dicek" (Normal atau Anomali di API) dalam kurang dari semenit (NFR-04).

Tidak ada *endpoint* kesehatan khusus; kode 401 dari ringkasan dashboard dipakai sebagai tanda API hidup.

## 13. Memperbarui

```bash
cd /opt/coldchain && sudo -u coldchain git pull
sudo -u coldchain backend/.venv/bin/pip install ./backend
sudo -u coldchain bash -c 'cd backend && set -a; . /etc/coldchain/backend.env; set +a; .venv/bin/alembic upgrade head'
sudo systemctl restart coldchain-api coldchain-worker
```

Ambil cadangan dulu bila ada revisi migrasi baru. Bangun dan salin ulang `frontend/dist` bila frontend berubah.

## 14. Masalah umum

| Gejala | Kemungkinan sebab |
|---|---|
| API gagal start, log menyebut `CORS_ORIGINS` | Origin berisi wildcard atau garis miring akhir; perbaiki atau kosongkan |
| API gagal start, log menyebut zona waktu | `REPORT_TIMEZONE` bukan nama zona IANA yang valid |
| Semua pengukuran "Belum dianalisis" | Worker mati atau `MODEL_PATH` salah; lihat `journalctl -u coldchain-worker` |
| Perangkat mendapat 401 | Kredensial salah, atau perangkat dinonaktifkan |
| Dashboard kosong dengan galat jaringan | nginx tidak meneruskan `/api/`, atau API mati |
| Berkas cadangan tidak muncul | Cek `journalctl -u coldchain-backup`; `DATABASE_URL` salah atau `pg_dump` tidak terpasang |

## 15. Yang sudah dan belum diuji

Diuji nyata (di macOS dengan PostgreSQL 16 di Docker): `deploy/backup.sh` membuat dump berizin 600, dump bisa dipulihkan penuh ke database baru, jalur gagal keluar dengan kode 1 tanpa meninggalkan berkas setengah jadi, retensi menghapus berkas lama, dan `deploy/nginx.conf` lolos `nginx -t` dengan sertifikat uji. `tools.create_admin` diuji otomatis.

**Belum diuji**: berkas systemd dan seluruh urutan langkah di server Linux sungguhan, penerbitan sertifikat Let's Encrypt, dan kinerja di server tujuan. Uji beban di satu laptop ada di `docs/LOAD_TEST.md`; ulangi di server nyata dengan nginx di depan API. Jalankan bagian 12 pada server pertama dan perbaiki dokumen ini bila ada langkah yang meleset.
