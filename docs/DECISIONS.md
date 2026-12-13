# DECISIONS

Dua bagian: keputusan yang sudah ditetapkan (beserta alasannya) dan keputusan yang masih terbuka. Agent tidak boleh memutuskan sendiri item terbuka yang berdampak pada kontrak, skema, atau model. Bila tugas memaksa pilihan, ambil usulan, tulis asumsinya di laporan, dan minta konfirmasi.

Nomor D-01 sampai D-18 mengikuti SDD v1.1 tabel 34 supaya bisa dirujuk silang.

## A. Sudah ditetapkan

| Kode | Keputusan | Alasan | Tanggal |
|---|---|---|---|
| A-01 | Python 3.11+, FastAPI, SQLAlchemy 2, Alembic, Pydantic v2 | Proposal menyebut Python untuk analitik; satu bahasa untuk API, worker, dan pelatihan model memperkecil beban tim kecil | 2026-12 |
| A-02 | PostgreSQL 16 sebagai database (menutup D-02) | *Partial unique index* dan `ON CONFLICT` dipakai langsung untuk idempotensi dan penggabungan job; SQLite tidak mendukung semuanya dengan semantik yang sama | 2026-12 |
| A-03 | Kontrak awal penerimaan data mengikuti payload SDD 9.1 | Belum ada kontrak lain dari tim perangkat | 2026-12 |
| A-04 | Layered architecture tanpa lapisan repository | YAGNI; lihat ARCHITECTURE bagian 2 | 2026-12 |
| A-05 | Tes berjalan di PostgreSQL asli | Perilaku `ON CONFLICT` dan *partial index* harus teruji, bukan ditiru | 2026-12 |
| A-06 | `measured_at` tanpa zona waktu ditolak per item (`measured_at_no_timezone`) | Menebak zona waktu bisa menggeser data berjam-jam secara diam-diam. SDD belum menyebut kasus ini secara eksplisit; usulan, perlu konfirmasi tim perangkat | 2026-12 |
| A-07 | `event_id` sama dengan isi berbeda: baris pertama dipertahankan, audit `event_id_conflict` | Data mentah tidak boleh ditimpa | 2026-12 |
| A-08 | Kalkulator es bukan AI; rumus dan parameter milik tim Teknik Logistik | Keputusan tim | 2026-10 |
| A-09 | Tidak ada modul notifikasi | SRS tidak memuat kebutuhannya; server tidak bisa memberi alert *real-time* saat perangkat offline | 2026-10 |
| A-10 | Token pengguna: string acak buram (`secrets.token_urlsafe(32)`), disimpan sebagai hash SHA-256 di tabel `user_sessions`, dikirim lewat `Authorization: Bearer`. Berlaku `TOKEN_TTL_HOURS` (default 12 jam), tanpa *refresh*. Kata sandi tetap scrypt (menutup D-04) | Paling sederhana yang cukup: tanpa dependency baru (JWT butuh pustaka atau tanda tangan buatan sendiri), dapat dicabut seketika, dan pengguna yang dinonaktifkan langsung kehilangan akses karena status dicek di database pada tiap permintaan. Biaya: satu kueri per permintaan dan satu tabel tambahan (migrasi 0002). Dikonfirmasi pengguna | 2026-12 |
| A-11 | Pengukuran pertama tanpa pendahulu (menutup D-07): `delta`, `delta_per_minute`, `gap_minutes`, `trend_3` bernilai 0 dan `has_prev = 0` | Usulan dokumen; pohon tetap bisa membedakan kasus ini lewat `has_prev`. Berasal dari rekomendasi pengembang, perlu konfirmasi tim ML | 2026-12 |
| A-12 | Fitur awal model: `temperature`, `delta`, `delta_per_minute`, `gap_minutes`, `has_prev`, `trend_3`. Batas komoditas tidak dipakai. Daftar final tetap mengikuti D-14 | Fitur hanya dari deret suhu, tidak bergantung pada batas yang belum disepakati dan tidak membocorkan label berbasis ambang. Rekomendasi pengembang | 2026-12 |
| A-13 | Pipeline pelatihan diuji dengan dataset sintetis berlabel episode kejadian; metrik dari data sintetis tidak boleh diklaim sebagai kinerja model | Label nyata belum ada (D-20 tetap terbuka). Lihat `ml/README.md` | 2026-12 |
| A-14 | Dependency baru: `scikit-learn` (membawa `numpy`, `scipy`, `joblib`) | Decision Tree dan penyimpanan artefak model (`joblib`) disyaratkan SRS dan ML_SPEC; tidak ada alternatif pustaka standar | 2026-12 |
| A-15 | Koordinat pada respons hanya bila `latitude` dan `longitude` lengkap dan dalam rentang; selain itu keduanya `null` (T-44). Sumber dan format GPS dari perangkat tetap D-22 | Peta tidak boleh menggambar titik dari data setengah atau di luar rentang. Rekomendasi pengembang | 2026-12 |
| A-16 | Format unduhan laporan: CSV (menutup D-11) | Paling sederhana, terbuka di Excel dan Google Sheets, tanpa dependency baru. Rekomendasi pengembang, perlu konfirmasi tim | 2026-12 |
| A-17 | Dashboard dibangun di repository ini, folder `frontend/` terpisah dari `backend/` (menutup D-19). Tumpukan: Vite, React 18, TypeScript. Dependency: `react-router-dom` (rute), `openapi-fetch` dan `openapi-typescript` (tipe dibangkitkan dari `docs/openapi.json`, sehingga kontrak tidak ditulis ulang), `recharts` (grafik suhu), `leaflet` (peta jalur GPS), `vitest`, `jsdom` dan `@testing-library/react` (tes). Tanpa pustaka UI atau state global; CSS biasa | Satu repository memudahkan sinkron kontrak API dengan tampilan; frontend tidak mengimpor kode Python. Rekomendasi pengembang, perlu konfirmasi tim | 2026-12 |
| A-18 | Laporan CSV dibuat untuk orang awam: judul kolom Indonesia, waktu `YYYY-MM-DD HH:MM:SS` dalam WIB (`REPORT_TIMEZONE`), keterlambatan dalam kata, status berupa kata, BOM UTF-8, kolom teknis di ujung kanan. Mengubah format A-16; data lain tetap UTC | Pembaca laporan bukan orang teknis; timestamp ISO UTC dengan mikrodetik dan kode seperti `NORMAL` sulit dibaca. Rekomendasi pengembang atas masukan pengguna, perlu konfirmasi tim | 2026-12 |

## B. Terbuka (butuh konfirmasi tim)

| Kode | Keputusan | Usulan saat ini | Dampak bila salah | Pemilik konfirmasi |
|---|---|---|---|---|
| D-03 | Protokol perangkat: HTTPS REST, atau MQTT | HTTPS REST. MQTT, bila dipilih, memanggil layanan penerimaan yang sama | Komponen penerima dan autentikasi perangkat | Tim perangkat keras |
| D-05 | Kebijakan hasil lama (FR-29) | *Upsert* per `(measurement_id, model_version)`; hasil versi lama tetap tersimpan | Constraint `detection_results` | Tim |
| D-06 | Item `time_flag = 'AHEAD'` | Disimpan dan ditandai, tampil dengan penanda di dashboard | Fitur dan tampilan | Tim |
| D-08 | Data terlambat untuk pengiriman `SELESAI` | Diterima bila `measured_at` dalam masa pemasangan | Validasi M4 | Tim |
| D-09 | Nama pengemudi bagi `MANAJER` | Disembunyikan | Tampilan, UU PDP | Tim |
| D-10 | Lama penyimpanan data dan log audit | Belum ditetapkan | Kebijakan retensi | Tim |
| D-13 | Mekanisme worker | Polling `analysis_jobs`, satu worker | Penguncian bila worker bertambah | Tim |
| D-14 | Standar suhu tiap komoditas dan fitur final model | Fitur awal pada A-12; batas per pengiriman disimpan di `shipments` dan belum dipakai model | Pelatihan dan label | Tim, tim Teknik Logistik |
| D-15 | Angka mockup kalkulator (13,1 kg) berbeda dari hasil rumus (15,49 kg) untuk kasus yang sama | Memakai hasil rumus | Contoh antarmuka dan uji penerimaan | Tim Teknik Logistik |
| D-16 | Dimensi wadah masih asumsi dan belum diukur | Parameter dapat diganti lewat `IceModelParams` tanpa ubah kode | Luas permukaan A, volume efektif, status | Tim Teknik Logistik |
| D-17 | Batas rentang masukan kalkulator | Hanya berat dan durasi yang harus lebih dari 0 | Validasi M9 | Tim Teknik Logistik |
| D-18 | Tempat perhitungan kalkulator | Server lewat `/ice-calculations` | Satu implementasi rumus | Tim |
| D-20 | Sumber label dan metode pelabelan dataset Decision Tree | Sementara data sintetis hanya untuk uji pipeline (A-13); label nyata belum ada. Lihat `docs/ML_SPEC.md` bagian 2 | Seluruh pipeline model | Tim ML dan tim Teknik Logistik |
| D-21 | Frekuensi pembacaan sensor dan kapasitas buffer lokal | Belum ada | Ukuran batch, batas 100 item | Tim perangkat keras |
| D-22 | Sumber data GPS dan format koordinat | Belum ada; kolom `latitude` dan `longitude` opsional | Peta FR-37 | Tim perangkat keras |

D-04 (jenis token) ditutup oleh A-10. D-07 ditutup oleh A-11. D-11 ditutup oleh A-16. D-19 ditutup oleh A-17.

D-12 pada SDD (halaman Administrasi dan Kalkulator Es ditambahkan ke SDD dan SRS) sudah selesai dan tidak dicantumkan.

Catatan: HBR-11 dan BR-13 pada Proposal (kalkulator es) ditambahkan tanpa konfirmasi formal tim. Daftar komoditas kalkulator (Tuna, Cumi, Tongkol, Layang, Udang) berbeda dari daftar komoditas di Proposal; apakah "hasil laut" perlu ditambahkan ke Proposal juga belum diputuskan.

## C. Cara mencatat keputusan baru

Tambahkan baris di bagian A dengan tanggal, atau pindahkan dari B ke A dengan alasan. Bila keputusan mengubah kontrak, skema, atau model, perbarui `docs/API.md`, `docs/ARCHITECTURE.md`, atau `docs/ML_SPEC.md` pada commit yang sama.
