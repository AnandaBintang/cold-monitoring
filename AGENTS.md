# AGENTS.md

Aturan kerja untuk AI agent (dan manusia) di repository ini. Baca berkas ini sampai selesai sebelum mengubah apa pun, lalu baca `docs/PRD.md` dan `docs/ARCHITECTURE.md`.

Proyek: **Smart Cold Chain Monitoring** (Computing Project, Kelompok 4). Repository ini adalah sisi Informatika: backend, database, deteksi anomali, dan kontrak dengan dashboard serta perangkat IoT.

## 1. Urutan baca

1. `AGENTS.md` (berkas ini): aturan.
2. `docs/PRD.md`: apa yang dibangun dan apa yang tidak.
3. `docs/ARCHITECTURE.md`: struktur kode, alur data, pola desain.
4. `docs/API.md`: kontrak endpoint.
5. `docs/DECISIONS.md`: keputusan yang sudah dan belum ditetapkan. Jangan memutuskan sendiri item yang masih terbuka.
6. `TASKS.md`: pilih satu tugas, kerjakan, centang.
7. `docs/ML_SPEC.md` hanya saat mengerjakan deteksi anomali. `docs/ICE_CALCULATOR.md` hanya saat mengerjakan kalkulator es.

Kode dan migrasi adalah sumber kebenaran untuk detail implementasi. Dokumen bisa tertinggal. Bila dokumen dan kode berbeda, laporkan perbedaannya, jangan diam-diam memilih salah satu.

## 2. Batasan produk (tidak boleh dilanggar)

Boleh: deteksi anomali suhu dengan Decision Tree, keluaran hanya `Normal` atau `Anomali`, dijalankan di server setelah data diterima.

Dilarang kecuali diminta eksplisit oleh pengguna untuk tugas saat ini:
- Estimasi sisa masa simpan.
- Klasifikasi `Normal`, `Peringatan`, `Kritis`.
- *Chatbot* atau LLM di dalam produk.
- Kontrol pendingin dari server saat perangkat offline.
- Pembayaran, akuntansi, ERP.
- Firmware mikrokontroler.
- Klaim *real-time* untuk data yang sebenarnya tertunda akibat offline.
- Modul notifikasi (SDD tidak memuatnya).

Kalkulator es (M9) bukan AI. Rumus dan parameternya milik tim Teknik Logistik. Jangan mengubah rumus atau parameter, dan jangan menilai ketepatan fisiknya.

## 3. Pola desain dan aturan folder

Pola: **layered architecture** tiga lapis dengan service bergaya *transaction script*. Tidak ada lapisan *repository* terpisah sampai ada kueri yang sama dipakai oleh dua service atau lebih (YAGNI).

```
api  (router tipis)  ->  services  (logika bisnis, batas transaksi)  ->  models + db
```

Arah dependensi hanya ke bawah. Kode Python ada di `backend/`; kecuali disebut lain, path pada tabel di bawah dan di dokumen lain (`app/...`, `ml/...`, `tests/...`, `tools/...`, `migrations/...`) relatif terhadap `backend/`, dan perintah `pytest`, `alembic`, serta `python -m ...` dijalankan dari folder itu. `frontend/` berisi dashboard (lihat bagian 3a) dan `docs/` ada di akar.

Aturan yang ditegakkan di backend:

| Folder | Isi | Boleh mengimpor | Dilarang |
|---|---|---|---|
| `app/api/` | Router FastAPI, dependency auth (`deps.py`), pemetaan exception ke HTTP | `schemas`, `services`, `db` | Kueri SQL, logika bisnis |
| `app/schemas/` | Model Pydantic untuk request dan response | `pydantic`, pustaka standar | `models`, `services` |
| `app/services/` | Logika bisnis, satu berkas per modul, memiliki batas transaksi | `models`, `security`, `config`, `ml` | `api`, `fastapi`, objek HTTP |
| `app/models.py` | Model SQLAlchemy (pecah menjadi paket `app/models/` bila melebihi sekitar 400 baris) | `sqlalchemy` | `services`, `api` |
| `app/ml/` | Kode ML yang dipakai saat inferensi: `features.py`, `model.py` | `numpy`, `scikit-learn` | `api`, kueri DB |
| `app/worker.py` | Titik masuk *worker* deteksi (`python -m app.worker`) | `services`, `db` | Logika deteksi di dalamnya |
| `ml/` | Skrip offline: pelatihan, evaluasi, dataset, artefak model | `app.ml.features` | Dijalankan oleh layanan produksi |
| `migrations/` | Alembic, satu revisi per perubahan skema | | Mengubah revisi yang sudah dipakai |
| `tools/` | Skrip bantu: `seed`, `simulator` | `app` | Dipakai oleh kode produksi |
| `tests/` | `test_<modul>.py`, berjalan di PostgreSQL asli | | SQLite, *mock* untuk database |
| `docs/` | Dokumen proyek | | Rahasia, kredensial |

Aturan tambahan:
- **Satu fitur, satu modul.** Setiap modul SDD punya berkas sendiri di tiap lapis: `api/shipments.py`, `schemas/shipments.py`, `services/shipments.py`, `tests/test_shipments.py`.
- **Router tipis.** Router memvalidasi lewat skema, memanggil satu fungsi service, memetakan exception ke kode HTTP. Tidak ada `session.query` atau `select` di router.
- **Service menerima `Session` sebagai argumen pertama** dan tidak membuat koneksi sendiri. Service yang mengubah data memiliki `commit` dan `rollback`; service yang hanya membaca tidak melakukan commit.
- **Service tidak mengenal HTTP.** Kegagalan dilaporkan lewat exception domain (contoh: `AuthError`, `BatchTooLarge`), dan router yang menerjemahkannya.
- **Fitur model didefinisikan sekali** di `app/ml/features.py`. Pelatihan dan inferensi memakai fungsi yang sama supaya tidak terjadi *train-serve skew*.
- **Kalkulator es berdiri sendiri.** `services/ice_calculator.py` tidak menyentuh database dan tidak mengimpor model sensor.
- **Tidak ada dependency baru** tanpa alasan tertulis di `docs/DECISIONS.md`. Pustaka standar dan stack yang ada didahulukan.

## 3a. Frontend

`frontend/` adalah aplikasi Vite, React, dan TypeScript yang terpisah dari `backend/`:
- Tidak mengimpor kode Python dan tidak membaca database. Satu-satunya kontrak adalah API (`docs/API.md`, `docs/openapi.json`). Perubahan kontrak memperbarui kedua sisi pada commit yang sama.
- Tipe API dibangkitkan dari `docs/openapi.json`; jangan menulis ulang tipe tangan yang menduplikasi kontrak.
- Label waktu selalu "diukur pada" (`measured_at`) dan "diterima server pada" (`received_at`). Hasil deteksi ditampilkan sebagai teks dan simbol, bukan hanya warna (NFR-13). Di antarmuka `Normal` bernama "Aman" dan `Anomali` bernama "Perlu dicek" (A-28); keluaran model tetap dua kelas. Bahasa antarmuka Indonesia (NFR-14).
- Tidak ada rahasia di kode atau di Git; alamat API lewat variabel lingkungan Vite.
- Dilarang di UI sama seperti produk (bagian 2): tanpa estimasi masa simpan, tanpa tiga kelas status, tanpa chatbot.

## 4. Aturan data (inti sistem)

1. `measured_at` adalah waktu sensor. `received_at` adalah waktu server menerima. Keduanya disimpan terpisah dan tidak pernah dipertukarkan.
2. Semua waktu disimpan sebagai `TIMESTAMPTZ` dalam UTC. Masukan tanpa zona waktu ditolak, tidak ditebak.
3. Idempotensi lewat `UNIQUE (device_id, event_id)` dan `INSERT ... ON CONFLICT DO NOTHING`. Jangan mengecek dulu lalu menyisipkan (rawan *race*).
4. Acknowledgment hanya dikirim setelah `COMMIT` berhasil. Transaksi gagal berarti 503 dan tidak ada item yang diakui.
5. Pemrosesan dan tampilan histori selalu berurutan menurut `measured_at`, bukan urutan kedatangan.
6. Data mentah sensor tidak pernah ditimpa. Hasil deteksi disimpan di `detection_results` dan merujuk `measurement_id`, `model_version`, `analyzed_at`.
7. Data terlambat membuat atau memperbarui `analysis_jobs` dengan `from_measured_at` paling awal. Hasil lama diproses ulang lewat *upsert*, bukan baris ganda.
8. Gangguan pada deteksi tidak boleh menghentikan penerimaan data (NFR-16).
9. Dashboard dan API membaca "terakhir diukur" dari `measured_at`, tidak dari `received_at`.

## 5. Keamanan

- Tidak ada rahasia, token, atau kata sandi di kode atau di Git. Semua lewat variabel lingkungan; `.env.example` hanya berisi nilai contoh.
- Kredensial perangkat: acak (`secrets.token_urlsafe`), tampil sekali, disimpan sebagai hash SHA-256, dibandingkan dengan `hmac.compare_digest`. Kata sandi pengguna: scrypt.
- Pesan error ke klien bersifat umum. Detail teknis hanya di log. Jangan memasukkan *stack trace*, SQL, atau nama tabel ke respons.
- Validasi di batas sistem (payload perangkat dan request pengguna). Kode di dalam tidak mengulang validasi yang sama.
- Kejadian penting dicatat di `audit_logs` tanpa menyimpan rahasia.

## 6. Konvensi kode

- Python 3.11 atau lebih baru, tipe pada fungsi publik, `snake_case`. Identifier dan kode reason dalam bahasa Inggris (contoh: `temperature_not_numeric`). Komentar, docstring, pesan error ke pengguna, dan dokumen dalam bahasa Indonesia.
- Nama field konsisten di API, skema, model, dan dokumen: `device_id`, `shipment_id`, `event_id`, `measured_at`, `received_at`, `temperature`, `humidity`. Jangan menciptakan sinonim.
- Label deteksi di API: `Normal` dan `Anomali` (di UI diberi nama "Aman" dan "Perlu dicek", A-28). Di database: `NORMAL` dan `ANOMALI`. Peran: `ADMINISTRATOR`, `OPERATOR`, `MANAJER`. Status pengiriman: `AKTIF`, `SELESAI`.
- Endpoint di bawah `/api/v1`. Perubahan yang merusak kompatibilitas butuh `/api/v2`.
- Fungsi pendek, satu tanggung jawab. Hindari kelas dan abstraksi yang hanya dipakai satu kali.
- Migrasi: `alembic revision --autogenerate -m "..."`, lalu **baca hasilnya** sebelum dipakai. Jangan mengedit migrasi yang sudah dijalankan di lingkungan lain; buat revisi baru.
- Format dan lint mengikuti konfigurasi repository bila ada. Bila belum ada, jangan menambahkan *formatter* baru tanpa diminta.

## 7. Pengujian

- Tes berjalan di PostgreSQL asli (`coldchain_test`). Jangan beralih ke SQLite atau *mock* database, karena `ON CONFLICT` dan *partial unique index* tidak terwakili.
- Setiap tugas yang mengubah perilaku wajib menambah tes. Kasus yang harus dipertimbangkan: normal, anomali, batch, kirim ulang, data terlambat, urutan acak, timestamp tanpa zona waktu, dan kegagalan transaksi.
- Tes konkurensi (retry paralel) sudah ada untuk ingest. Pertahankan.
- Jangan menyebut tes lulus bila belum dijalankan. Laporkan jumlah lulus dan gagal apa adanya.
- Jangan mengarang hasil evaluasi model. Angka evaluasi hanya dari eksekusi nyata dengan dataset yang terdokumentasi.

## 8. Cara bekerja per tugas

1. Pilih satu tugas dari `TASKS.md`. Baca kriteria selesai dan kebutuhan SRS (FR) yang ditautkan.
2. Periksa kode yang ada di area itu sebelum menulis.
3. Untuk perubahan yang menyentuh kontrak API, skema database, model, atau sinkronisasi: jelaskan dampaknya dulu dan tunggu konfirmasi bila bersifat merusak.
4. Buat perubahan terkecil yang memenuhi kriteria. Tidak ada refactor lebar di luar tugas.
5. Jalankan `pytest`. Perbaiki sampai hijau.
6. Perbarui dokumen yang terdampak (`docs/API.md`, `docs/ARCHITECTURE.md`, `docs/DECISIONS.md`) dan centang tugas di `TASKS.md`.
7. Laporkan: berkas yang diubah, keputusan penting, hasil tes yang benar-benar dijalankan, dan hal yang masih butuh konfirmasi. Bedakan fakta dari kode, asumsi, dan rekomendasi.

Bila instruksi pengguna bertentangan dengan berkas ini atau dengan `docs/PRD.md`, jelaskan konfliknya dan minta konfirmasi. Instruksi eksplisit terbaru dari pengguna untuk tugas yang sedang dikerjakan menang atas dokumen ini, kecuali yang berisiko merusak data atau kontrak.

## 9. Aturan menulis dokumen

Berlaku untuk dokumen, laporan, dan pesan commit, bukan untuk kode.

- Tanpa emoji.
- Bahasa Indonesia yang wajar. Pakai "toko online", bukan "toko daring".
- Istilah teknis asing ditulis miring: *batch*, *query*, *prompt*, *chunk*, *ground truth*, *mismatch*, *typo*, *standalone*, *noise*.
- Jangan pakai: "masif", "esensial", "krusial", "lanskap e-commerce", "menghadirkan paradigma baru", "tidak dapat dipungkiri bahwa", "memainkan peran penting".
- Mulai dari masalah operasional nyata, bukan pembuka filosofis. Variasikan panjang kalimat; selingi kalimat panjang dengan yang pendek.
- Hindari daftar tiga serangkai yang dipaksakan ("cepat, andal, dan akurat").
- Jangan mengklaim sesuatu berhasil, teruji, atau akurat bila belum diverifikasi.

## 10. Git

- Jangan melakukan `commit` atau `push` kecuali diminta pengguna.
- Satu commit satu maksud. Pesan commit dalam bahasa Indonesia, kalimat perintah singkat.
- Jangan memasukkan `.env`, berkas model besar, atau dataset mentah ke Git.
