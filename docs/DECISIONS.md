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
| A-13 | Pipeline pelatihan diuji dengan dataset sintetis berlabel episode kejadian; metrik dari data sintetis tidak boleh diklaim sebagai kinerja model | Label nyata belum ada (metode pelabelan pada A-26, batasnya menunggu D-14). Lihat `ml/README.md` | 2026-12 |
| A-14 | Dependency baru: `scikit-learn` (membawa `numpy`, `scipy`, `joblib`) | Decision Tree dan penyimpanan artefak model (`joblib`) disyaratkan SRS dan ML_SPEC; tidak ada alternatif pustaka standar | 2026-12 |
| A-15 | Koordinat pada respons hanya bila `latitude` dan `longitude` lengkap dan dalam rentang; selain itu keduanya `null` (T-44). Sumber dan format GPS dari perangkat tetap D-22 | Peta tidak boleh menggambar titik dari data setengah atau di luar rentang. Rekomendasi pengembang | 2026-12 |
| A-16 | Format unduhan laporan: CSV (menutup D-11) | Paling sederhana, terbuka di Excel dan Google Sheets, tanpa dependency baru. Rekomendasi pengembang, perlu konfirmasi tim | 2026-12 |
| A-17 | Dashboard dibangun di repository ini, folder `frontend/` terpisah dari `backend/` (menutup D-19). Tumpukan: Vite, React 18, TypeScript. Dependency: `react-router-dom` (rute), `openapi-fetch` dan `openapi-typescript` (tipe dibangkitkan dari `docs/openapi.json`, sehingga kontrak tidak ditulis ulang), `recharts` (grafik suhu), `leaflet` (peta jalur GPS), `vitest`, `jsdom` dan `@testing-library/react` (tes). Tanpa pustaka UI atau state global; CSS biasa | Satu repository memudahkan sinkron kontrak API dengan tampilan; frontend tidak mengimpor kode Python. Rekomendasi pengembang, perlu konfirmasi tim | 2026-12 |
| A-18 | Laporan CSV dibuat untuk orang awam: judul kolom Indonesia, waktu `YYYY-MM-DD HH:MM:SS` dalam WIB (`REPORT_TIMEZONE`), keterlambatan dalam kata, status berupa kata, BOM UTF-8, kolom teknis di ujung kanan. Mengubah format A-16; data lain tetap UTC | Pembaca laporan bukan orang teknis; timestamp ISO UTC dengan mikrodetik dan kode seperti `NORMAL` sulit dibaca. Rekomendasi pengembang atas masukan pengguna, perlu konfirmasi tim | 2026-12 |
| A-19 | Protokol perangkat: HTTPS REST (menutup D-03). MQTT, bila nanti dipilih, memanggil layanan penerimaan yang sama | Sudah dibangun dan diuji. Dipilih oleh anggota tim (Ananda Bintang) pada 2026-12-14 sesuai usulan pengembang; perlu konfirmasi tim perangkat keras | 2026-12 |
| A-20 | Item dengan `time_flag = 'AHEAD'` (jam perangkat lebih cepat dari server) disimpan dan ditandai, tidak ditolak (menutup D-06) | Tidak ada data hilang; penanda tampil di dashboard dan CSV. Dipilih oleh anggota tim (Ananda Bintang) pada 2026-12-14 sesuai usulan pengembang; perlu konfirmasi tim | 2026-12 |
| A-21 | Data terlambat untuk pengiriman `SELESAI` diterima bila `measured_at` dalam masa pemasangan perangkat (menutup D-08) | Sah bagi skenario offline di kapal. Dipilih oleh anggota tim (Ananda Bintang) pada 2026-12-14 sesuai usulan pengembang; perlu konfirmasi tim | 2026-12 |
| A-22 | Nama pengemudi disembunyikan dari `MANAJER` (menutup D-09) | Privasi (UU PDP); hanya Administrator dan Operator yang melihat. Dipilih oleh anggota tim (Ananda Bintang) pada 2026-12-14 sesuai usulan pengembang; perlu konfirmasi tim | 2026-12 |
| A-23 | Retensi data dan log audit: tidak ada penghapusan otomatis untuk sementara (menutup D-10); kebijakan resmi menyusul. Cadangan database tetap dirotasi (`RETENTION_DAYS`, bawaan 14) | Aman untuk proyek akademik. Bila kebijakan ditetapkan, butuh fitur pembersihan atau pengarsipan. Dipilih oleh anggota tim (Ananda Bintang) pada 2026-12-14 sesuai usulan pengembang; perlu konfirmasi tim | 2026-12 |
| A-24 | Untuk kasus A kalkulator (Tuna 30 kg dan Cumi 20 kg, 28 C, 1,5 jam, luar 30 C) angka yang dipakai adalah hasil rumus 15,49 kg, bukan 13,1 kg pada mockup (menutup D-15) | Rumus dan parameter milik tim Teknik Logistik; mockup dianggap contoh kasar. Dipilih oleh anggota tim (Ananda Bintang) pada 2026-12-14 sesuai usulan pengembang; perlu konfirmasi tim Teknik Logistik | 2026-12 |
| A-25 | `latitude` dan `longitude` opsional dari perangkat; peta hanya menggambar titik yang valid (menutup D-22 untuk sisi backend) | Berfungsi apa pun keputusan tim perangkat keras. Format dan frekuensi GPS dari perangkat tetap perlu disepakati dengan mereka | 2026-12 |
| A-26 | Sumber label model: aturan domain dari tim Teknik Logistik, yaitu batas suhu per komoditas (menutup D-20 untuk metode). Batas itu sendiri masih menunggu D-14 | Paling cepat dijalankan. Kelemahan wajib diakui di laporan: model berisiko hanya mempelajari aturan yang sama dan tidak boleh diklaim lebih baik dari aturan itu (`docs/ML_SPEC.md` bagian 2). Dipilih oleh anggota tim (Ananda Bintang) pada 2026-12-14 sesuai usulan pengembang; perlu konfirmasi tim ML dan Teknik Logistik | 2026-12 |
| A-27 | Tes end-to-end frontend memakai `@playwright/test` (dev dependency, hanya di `frontend/`) dengan Chromium bawaannya, menjalankan backend dan PostgreSQL sungguhan tanpa *mock*. Database `coldchain_e2e` dibuat ulang tiap eksekusi; `tools/e2e_prepare.py` menolak nama database yang tidak berakhiran `_e2e` | Tes unit dengan jsdom tidak membuktikan alur login, peran, dialog konfirmasi, unduhan berkas, dan grafik di peramban sungguhan. Playwright mengelola peramban dan server uji sendiri, tanpa layanan eksternal. Biayanya: unduhan Chromium sekitar 590 MB di cache pengguna (di luar repository). Rekomendasi pengembang, perlu konfirmasi tim | 2026-12 |

## B. Terbuka (butuh konfirmasi tim)

| Kode | Keputusan | Usulan saat ini | Dampak bila salah | Pemilik konfirmasi |
|---|---|---|---|---|
| D-05 | Kebijakan hasil lama (FR-29) | *Upsert* per `(measurement_id, model_version)`; hasil versi lama tetap tersimpan | Constraint `detection_results` | Tim |
| D-13 | Mekanisme worker | Polling `analysis_jobs`, satu worker | Penguncian bila worker bertambah | Tim |
| D-14 | Standar suhu tiap komoditas (angka batas) dan fitur final model | Fitur awal pada A-12; batas per pengiriman disimpan di `shipments` dan belum dipakai model. Setelah A-26, angka batas ini menjadi syarat pelabelan | Pelatihan dan label | Tim, tim Teknik Logistik |
| D-16 | Dimensi wadah masih asumsi dan belum diukur | Parameter dapat diganti lewat `IceModelParams` tanpa ubah kode | Luas permukaan A, volume efektif, status | Tim Teknik Logistik |
| D-17 | Batas rentang masukan kalkulator | Hanya berat dan durasi yang harus lebih dari 0 | Validasi M9 | Tim Teknik Logistik |
| D-18 | Tempat perhitungan kalkulator | Server lewat `/ice-calculations` | Satu implementasi rumus | Tim |
| D-21 | Frekuensi pembacaan sensor dan kapasitas buffer lokal | Belum ada | Ukuran batch, batas 100 item | Tim perangkat keras |

D-04 (jenis token) ditutup oleh A-10. D-07 ditutup oleh A-11. D-11 ditutup oleh A-16. D-19 ditutup oleh A-17. D-03 oleh A-19, D-06 oleh A-20, D-08 oleh A-21, D-09 oleh A-22, D-10 oleh A-23, D-15 oleh A-24, D-22 oleh A-25, D-20 (metode) oleh A-26. Semuanya dipilih pada 2026-12-14 dan menunggu konfirmasi tim; `docs/LEMBAR_KEPUTUSAN.md` merangkumnya untuk rapat.

D-12 pada SDD (halaman Administrasi dan Kalkulator Es ditambahkan ke SDD dan SRS) sudah selesai dan tidak dicantumkan.

Catatan: HBR-11 dan BR-13 pada Proposal (kalkulator es) ditambahkan tanpa konfirmasi formal tim. Daftar komoditas kalkulator (Tuna, Cumi, Tongkol, Layang, Udang) berbeda dari daftar komoditas di Proposal; apakah "hasil laut" perlu ditambahkan ke Proposal juga belum diputuskan.

## C. Cara mencatat keputusan baru

Tambahkan baris di bagian A dengan tanggal, atau pindahkan dari B ke A dengan alasan. Bila keputusan mengubah kontrak, skema, atau model, perbarui `docs/API.md`, `docs/ARCHITECTURE.md`, atau `docs/ML_SPEC.md` pada commit yang sama.
