# API

Semua jalur di bawah `/api/v1`. Format JSON. Dokumentasi interaktif otomatis: `/docs` (Swagger) dan `/openapi.json` saat server berjalan. Berkas ini mencatat keputusan kontrak yang tidak terbaca dari OpenAPI.

Status: **[ada]** sudah diimplementasi dan diuji. Kontrak front-end (nama field kalkulator es, bentuk respons) tetap perlu dikonfirmasi dengan front-end developer sebelum dikunci.

## 1. Konvensi

- Waktu: ISO 8601 dengan zona waktu. Respons memakai UTC (`...Z`).
- Nama field: `device_id`, `shipment_id`, `event_id`, `measured_at`, `received_at`, `temperature`, `humidity`.
- Label deteksi di respons: `Normal` atau `Anomali`.
- Error: `{"detail": "<pesan umum>"}`. Tidak ada detail internal.
- Paginasi riwayat dan anomali: `limit` (default 100, maks 500) dan `cursor` keyset berbasis `measured_at` (bagian 2f).
- Peran: `ADMINISTRATOR`, `OPERATOR`, `MANAJER`. Tabel hak akses ada di bagian 4.
- CORS: mati secara bawaan. Dashboard di origin lain mengaktifkannya lewat `CORS_ORIGINS` (daftar origin eksplisit, tanpa wildcard). Hanya metode GET, POST, PUT dan header `Authorization`, `Content-Type` yang diizinkan; cookie lintas origin tidak dipakai karena autentikasi memakai header `Authorization`.

## 2. Penerimaan data perangkat **[ada]**

### POST /measurements

Header: `X-Device-Key: <kredensial perangkat>`

Request:

```json
{
  "device_id": "IOT-001",
  "shipment_id": "SHP-2026-001",
  "measurements": [
    {
      "event_id": "EVT-1001",
      "measured_at": "2026-10-20T10:00:00+07:00",
      "temperature": 3.2,
      "humidity": 75.4,
      "vibration": 0.2,
      "light_lux": 0,
      "latitude": -7.2575,
      "longitude": 112.7521
    }
  ]
}
```

Wajib per item: `event_id`, `measured_at`, `temperature`. Lainnya opsional (`humidity`, `vibration`, `light_lux`, `latitude`, `longitude`). Angka suhu pada contoh adalah ilustrasi, bukan standar komoditas.

Respons 200 (permintaan diproses; hasil per item di isi):

```json
{
  "accepted": ["EVT-1001"],
  "duplicates": [],
  "rejected": [
    { "index": 1, "event_id": "EVT-1002", "reason": "temperature_not_numeric" }
  ]
}
```

Arti untuk perangkat:
- `accepted` dan `duplicates`: aman ditandai tersinkronisasi dan dihapus dari antrean lokal.
- `rejected`: jangan dikirim ulang apa adanya. Item cacat akan ditolak lagi.
- Item yang tidak tercantum di ketiganya tidak boleh dianggap diterima.

| Status | Arti |
|---|---|
| 200 | Diproses. Lihat isi respons per item. |
| 401 | Autentikasi perangkat gagal. |
| 403 | Perangkat tidak terkait dengan `shipment_id`. |
| 413 | Jumlah item melebihi batas (default 100). |
| 422 | Payload tidak terbaca (bukan JSON valid, `measurements` kosong, field wajib hilang di level atas). |
| 503 | Transaksi gagal. **Tidak ada** item yang diakui. Kirim ulang seluruh batch. |

Kode alasan penolakan per item (`reason`): `item_not_object`, `event_id_missing`, `event_id_invalid`, `measured_at_missing`, `measured_at_invalid`, `measured_at_no_timezone`, `measured_at_outside_attachment`, `temperature_missing`, `temperature_not_numeric`, `temperature_out_of_range`, serta `<field>_not_numeric` dan `<field>_out_of_range` untuk `humidity`, `vibration`, `light_lux`, `latitude`, `longitude`. Daftar yang berlaku ada di `app/services/validation.py` dan `app/services/ingestion.py`; periksa kode bila ragu.

Perilaku penting:
- Kirim ulang `event_id` yang sama dengan isi sama: masuk `duplicates`, tidak ada baris baru.
- `event_id` sama dengan isi berbeda: baris pertama dipertahankan, masuk `duplicates`, dan dicatat audit `event_id_conflict`.
- `measured_at` lebih dari 300 detik di depan waktu server: tetap disimpan dengan `time_flag = 'AHEAD'`.
- Urutan item dalam batch tidak berpengaruh pada hasil.

## 2f. Riwayat pengukuran **[ada]** (semua peran login)

### GET /shipments/{id}/measurements

Query: `from`, `to` (ISO 8601 **dengan zona waktu**, keduanya inklusif terhadap `measured_at`; tanpa zona waktu: 422), `limit` (default 100, 1 sampai 500), `cursor`.

```json
{
  "items": [
    {
      "measurement_id": 12, "event_id": "EVT-1001", "device_id": "IOT-001",
      "measured_at": "2026-12-06T08:00:00Z", "received_at": "2026-12-06T09:30:10Z",
      "delay_seconds": 5410.0, "time_flag": "NORMAL",
      "temperature": -18.5, "humidity": 75.4, "vibration": null, "light_lux": null,
      "latitude": -6.2088, "longitude": 106.8456,
      "detection": {"label": "Normal", "model_version": "synthetic-v1", "analyzed_at": "2026-12-06T09:30:20Z"}
    }
  ],
  "next_cursor": "MjAyNi0xMi0wNlQwODowMDowMCswMDowMHwxMg"
}
```

- Urutan `measured_at` menaik, lalu `id`; data terlambat muncul di posisi kronologis, bukan di akhir. `measured_at` dan `received_at` selalu dikirim terpisah, `delay_seconds` = selisihnya.
- Paginasi keyset: kirim `next_cursor` apa adanya sebagai `cursor`; `null` berarti halaman terakhir. Cursor buram dan hanya berlaku untuk urutan ini; cursor rusak memberi 422. Pengukuran yang tiba saat Anda menelusuri halaman ikut muncul bila posisinya di depan kursor.
- `detection` selalu ada; isinya `null` bila belum dianalisis (lihat 2e). `latitude` dan `longitude` hanya terisi bila perangkat mengirim keduanya dan nilainya dalam rentang (-90 sampai 90, -180 sampai 180); selain itu keduanya `null`, jadi peta tidak menggambar titik palsu. Format koordinat dari perangkat masih menunggu D-22; kolom bersifat opsional.
- Kueri memakai indeks `(shipment_id, measured_at)`; uji memeriksa rencana kueri.

### GET /shipments/{id}/anomalies (semua peran login)

Parameter dan bentuk respons sama dengan riwayat, tetapi hanya pengukuran yang hasil deteksi terbarunya `Anomali`, urut `measured_at` menaik, berhalaman. Pengukuran yang belum dianalisis tidak muncul. Setiap item memuat `model_version` dan `analyzed_at`.

### GET /shipments/{id}/report (semua peran login)

Unduhan laporan pengiriman dalam CSV (keputusan A-16), `Content-Type: text/csv; charset=utf-8` dan `Content-Disposition: attachment; filename="<shipment_id>.csv"`. Parameter `format` hanya menerima `csv` (bawaan); nilai lain 422.

Berkas dibuat untuk dibaca orang awam di Excel atau Google Sheets (keputusan A-18). Satu baris per pengukuran, urut waktu ukur. Berkas diawali BOM UTF-8 agar simbol `°` terbaca benar. Kolom:

| Kolom | Isi |
|---|---|
| `ID Pengiriman`, `ID Perangkat` | Pengenal pengiriman dan perangkat |
| `Diukur pada (WIB)` | Waktu sensor mengukur, bentuk `2026-12-13 22:44:07`, tanpa pecahan detik |
| `Diterima server pada (WIB)` | Waktu server menerima data, bentuk sama |
| `Keterlambatan` | Selisih keduanya dalam kata, misalnya `1 jam 30 menit` atau `kurang dari 1 menit` |
| `Suhu (°C)`, `Kelembapan (%)` | Nilai ukur; kosong bila tidak ada |
| `Status` | `Normal`, `Anomali`, atau `Belum dianalisis` (tidak pernah dianggap Normal) |
| `Garis lintang`, `Garis bujur` | Koordinat; kosong kecuali lengkap dan valid (A-15) |
| `Getaran`, `Cahaya (lux)` | Nilai ukur; kosong bila tidak ada |
| `Catatan waktu` | `Jam perangkat lebih cepat dari server` bila waktu ukur melewati waktu server melebihi toleransi |
| `ID kejadian`, `Versi model` | Untuk penelusuran teknis |

Zona waktu tampilan diatur oleh `REPORT_TIMEZONE` (bawaan `Asia/Jakarta`, tertulis WIB di judul kolom). Hanya berkas ini yang dikonversi; API lain dan database tetap UTC. Nama pengemudi tidak disertakan. Teks yang berasal dari perangkat (`ID Perangkat`, `ID kejadian`) yang diawali `=`, `+`, `-`, `@` diberi awalan `'` agar tidak dijalankan sebagai rumus. Pengukuran dibaca dan dialirkan per potongan 2.000 baris sehingga memori tidak tumbuh bersama data (sekitar 1,2 detik untuk 40.000 baris). Unduhan bukan snapshot tunggal: pengukuran yang tiba selama unduhan bisa ikut atau tidak. Untuk pengiriman sangat besar pertimbangkan batas waktu proxy.

Pemisah kolom adalah koma. Excel dengan pengaturan regional Indonesia kadang membuka berkas bertitik-koma saja; bila semua isi masuk satu kolom, pakai Data, From Text/CSV, lalu pilih pemisah koma, atau buka lewat Google Sheets.

### GET /dashboard/summary (semua peran login)

Parameter `status` (`AKTIF` bawaan, atau `SELESAI` untuk pengiriman yang sudah sampai). Tiap kartu memuat batas suhu (`temp_min_c`, `temp_max_c`), `status`, dan `closed_at` selain data terakhir.

`GET /shipments/{id}` mengembalikan satu pengiriman beserta `devices` (perangkat yang pernah terpasang dan masa pasangnya).


```json
{
  "active_shipments": 1,
  "anomaly_total": 2,
  "shipments": [
    {
      "shipment_id": "SHP-2026-001", "commodity_type": "Tuna", "origin": "Jakarta", "destination": "Bandung",
      "anomaly_count": 2,
      "last_measurement": {
        "measured_at": "...Z", "received_at": "...Z", "delay_seconds": 12.4,
        "temperature": 3.1, "humidity": 75.4, "device_id": "IOT-001",
        "detection": {"label": "Normal", "model_version": "synthetic-v1", "analyzed_at": "...Z"}
      }
    }
  ]
}
```

Hanya pengiriman `AKTIF`. `last_measurement` memakai `measured_at` terbesar (bukan baris yang terakhir diterima) dan `null` bila belum ada data. `delay_seconds` = `received_at - measured_at`: nilai besar berarti data tiba terlambat (perangkat sempat offline), sehingga dashboard tidak boleh menampilkannya sebagai pembacaan *real-time*. `anomaly_count` menghitung pengukuran dengan label terbaru `Anomali`.

### GET /shipments/{id}/traceability (semua peran login)

Riwayat lengkap tanpa paginasi, tetap tersedia setelah pengiriman `SELESAI`:

```json
{
  "shipment": {"shipment_id": "...", "status": "SELESAI", "driver_name": null, "...": "..."},
  "devices": [{"shipment_id": "...", "device_id": "IOT-001", "attached_at": "...Z", "detached_at": "...Z"}],
  "summary": {"total_measurements": 4, "analyzed": 3, "not_analyzed": 1, "anomalies": 1,
              "first_measured_at": "...Z", "last_measured_at": "...Z"},
  "measurements": ["... item yang sama dengan riwayat, urut measured_at ..."]
}
```

`driver_name` bernilai `null` bagi `MANAJER` (keputusan A-22). Pengiriman dengan puluhan ribu pengukuran menghasilkan respons besar; untuk penelusuran bertahap pakai `/measurements`, dan untuk unduhan lengkap pakai `/report` (CSV).

## 2e. Hasil deteksi pada respons baca **[ada]**

Setiap pengukuran pada respons riwayat dan anomali membawa objek hasil dengan bentuk tetap (NFR-21):

```json
{"label": "Anomali", "model_version": "synthetic-v1", "analyzed_at": "2026-12-06T09:30:00Z"}
```

`label` bernilai `Normal` atau `Anomali`. Ketiga field `null` bila pengukuran belum dianalisis. Bila beberapa versi model pernah menganalisis pengukuran yang sama, respons memakai hasil dengan `analyzed_at` terbaru; hasil versi lama tetap tersimpan (D-05). Implementasi: `schemas/detection.py` (`DetectionOut`) dan `services/detection.latest_results()` serta `detection_payload()`.

## 2a. Autentikasi pengguna **[ada]**

### POST /auth/login

Request: `{"username": "...", "password": "..."}`

Respons 200:

```json
{
  "access_token": "<token acak>",
  "token_type": "bearer",
  "expires_at": "2026-12-06T22:00:00Z",
  "user": {"id": 1, "username": "operator1", "full_name": "Operator Satu", "role": "OPERATOR"}
}
```

Endpoint pengguna lain memakai header `Authorization: Bearer <access_token>`.

- 401 `Username atau kata sandi salah.`: username tidak ada, kata sandi salah, atau pengguna nonaktif. Pesannya sama untuk ketiganya.
- 401 `Autentikasi gagal.`: token tidak ada, salah, kedaluwarsa, atau pemiliknya sudah dinonaktifkan.
- 403: token valid tetapi peran tidak berhak (lihat bagian 4).
- 422: `username` atau `password` kosong atau tidak ada.
- Login berhasil dan gagal masuk `audit_logs` (`login_success`, `login_failed`) tanpa kata sandi.
- Token berlaku `TOKEN_TTL_HOURS` jam (default 12). Belum ada *logout* dan *refresh*; login ulang setelah kedaluwarsa.

## 2b. Kelola pengguna **[ada]** (hanya `ADMINISTRATOR`)

| Metode | Jalur | Fungsi |
|---|---|---|
| GET | `/users` | Daftar semua pengguna |
| POST | `/users` | Tambah pengguna: `username` (3-50, huruf/angka/`._-`), `full_name`, `password` (min 8), `role`. 201 |
| GET | `/users/{id}` | Detail |
| PUT | `/users/{id}` | Ubah `full_name`, `password`, `role`, `is_active`; field yang tidak dikirim tidak berubah. `username` tidak dapat diubah |

Respons: `id`, `username`, `full_name`, `role`, `is_active`, `created_at`. Hash kata sandi tidak pernah dikembalikan.

- 409: `username` sudah dipakai; atau perubahan akan menyisakan nol Administrator aktif (menonaktifkan atau menurunkan peran Administrator aktif terakhir).
- 422: `role` di luar `ADMINISTRATOR`/`OPERATOR`/`MANAJER`, atau field tidak valid.
- 404: id tidak ada. Tidak ada `DELETE`; nonaktifkan dengan `is_active: false`. Pengguna nonaktif langsung kehilangan token yang masih berlaku.
- Audit: `user_created` dan `user_updated` (dengan `user_id` pelaku). `user_updated` hanya mencatat nama field yang berubah, tidak pernah kata sandi.

## 2c. Perangkat **[ada]** (`ADMINISTRATOR`; daftar juga dapat dibaca `OPERATOR` untuk memilih perangkat saat membuat pengiriman)

| Metode | Jalur | Fungsi |
|---|---|---|
| GET | `/devices` | Daftar perangkat: `device_id`, `description`, `is_active`, `registered_at`, `active_shipment_id` (pengiriman aktif yang memakainya, atau null) |
| POST | `/devices` | Registrasi: `device_id` (huruf/angka/`._-`), `description` opsional. 201 |
| PUT | `/devices/{id}` | Aktifkan atau nonaktifkan: `{"is_active": bool}`. Perangkat nonaktif ditolak saat mengirim data. 404 bila tidak ada. Audit: `device_activated`, `device_deactivated` |

`GET /audit-logs?limit=50` (maksimum 200, hanya `ADMINISTRATOR`) mengembalikan aktivitas terbaru lebih dulu: `created_at`, `actor_type`, `actor_name`, `action`, `entity`, `entity_id`. Hanya baca. `GET /shipments/{id}/syncs` mengembalikan riwayat kiriman data (`received_at`, `device_id`, jumlah total, diterima, duplikat, ditolak) dari perangkat yang terpasang pada pengiriman itu selama masa pemasangannya.

Respons 201 memuat `credential` (acak, `secrets.token_urlsafe(32)`) **satu kali saja**. Server hanya menyimpan hash SHA-256; daftar dan detail tidak pernah memuat kredensial, jadi bila hilang perangkat harus diregistrasi ulang. 409 bila `device_id` sudah ada. Audit: `device_registered`.

## 2d. Pengiriman **[ada]**

| Metode | Jalur | Peran | Fungsi |
|---|---|---|---|
| GET | `/shipments?status=AKTIF\|SELESAI` | semua peran login | Daftar, terbaru dahulu |
| POST | `/shipments` | ADMINISTRATOR, OPERATOR | Buat. Wajib `commodity_type`; opsional `temp_min_c`, `temp_max_c`, `origin`, `destination`, `driver_name`. 201 |
| PUT | `/shipments/{id}` | ADMINISTRATOR, OPERATOR | Ubah field yang dikirim. Status tidak bisa diubah di sini |
| POST | `/shipments/{id}/close` | ADMINISTRATOR, OPERATOR | Tutup pengiriman |

- `shipment_id` dibangkitkan server: `SHP-{tahun UTC}-{urut 3 digit}`. Nomor urut diambil dalam transaksi dengan kunci penasihat PostgreSQL, sehingga permintaan paralel tidak menghasilkan ID sama. Nomor urut dihitung dari ID terbesar pada tahun itu.
- 404 id tidak ada. 409 mengubah atau menutup pengiriman `SELESAI`. 422 bila `temp_min_c` lebih besar dari `temp_max_c` (juga setelah digabung dengan nilai tersimpan pada PUT) atau input tidak valid.
- Menutup mengisi `closed_at`, mengubah status ke `SELESAI`, dan mengisi `detached_at` semua relasi perangkat yang masih terbuka, dalam satu transaksi. Data terlambat tetap diterima selama `measured_at` dalam masa pemasangan (D-08).
- `driver_name` bernilai `null` bagi `MANAJER` (keputusan A-22).
- Audit: `shipment_created`, `shipment_updated`, `shipment_closed`.

### POST /shipments/{id}/devices (ADMINISTRATOR, OPERATOR)

Request: `{"device_id": "IOT-001", "attached_at": "<ISO 8601 dengan zona waktu, opsional>"}`. Tanpa `attached_at`, dipakai waktu server. Respons 201: `shipment_id`, `device_id`, `attached_at`, `detached_at` (null).

- `attached_at` menjadi batas bawah validasi `measured_at` di penerimaan data. Isi lebih awal bila perangkat sudah mengukur sebelum didaftarkan.
- 422: perangkat tidak terdaftar atau nonaktif; `attached_at` tanpa zona waktu atau di masa depan.
- 409: pengiriman `SELESAI`; perangkat masih terpasang aktif di pengiriman lain (dijamin indeks unik parsial, jadi dua permintaan paralel hanya satu yang menang); atau perangkat pernah terpasang di pengiriman ini (kunci primer `(shipment_id, device_id)`, satu pasangan hanya satu baris).
- 404: pengiriman tidak ada. Audit: `device_attached`.

## 3. Indeks endpoint **[ada]**

Spesifikasi mesin-terbaca ada di `docs/openapi.json` (dibuat dari folder `backend/` dengan `python -m tools.export_openapi`, tes memastikan berkas ini sinkron dengan kode). Tabel berikut harus memuat setiap endpoint di OpenAPI; tes memeriksanya.

| Metode | Jalur | Akses | Bagian |
|---|---|---|---|
| POST | `/measurements` | perangkat (`X-Device-Key`) | 2 |
| POST | `/auth/login` | publik | 2a |
| GET | `/users` | ADMINISTRATOR | 2b |
| POST | `/users` | ADMINISTRATOR | 2b |
| GET | `/users/{id}` | ADMINISTRATOR | 2b |
| PUT | `/users/{id}` | ADMINISTRATOR | 2b |
| GET | `/devices` | ADMINISTRATOR, OPERATOR | 2c |
| POST | `/devices` | ADMINISTRATOR | 2c |
| PUT | `/devices/{id}` | ADMINISTRATOR | 2c |
| GET | `/audit-logs` | ADMINISTRATOR | 2c |
| GET | `/shipments` | semua peran login | 2d |
| POST | `/shipments` | ADMINISTRATOR, OPERATOR | 2d |
| PUT | `/shipments/{id}` | ADMINISTRATOR, OPERATOR | 2d |
| POST | `/shipments/{id}/close` | ADMINISTRATOR, OPERATOR | 2d |
| POST | `/shipments/{id}/devices` | ADMINISTRATOR, OPERATOR | 2d |
| GET | `/shipments/{id}/measurements` | semua peran login | 2f |
| GET | `/shipments/{id}/anomalies` | semua peran login | 2f |
| GET | `/shipments/{id}` | semua peran login | 2d |
| GET | `/shipments/{id}/syncs` | semua peran login | 2f |
| GET | `/shipments/{id}/traceability` | semua peran login | 2f |
| GET | `/shipments/{id}/report` | semua peran login | 2f |
| GET | `/dashboard/summary` | semua peran login | 2f |
| POST | `/ice-calculations` | semua peran login | 5 |

Autentikasi pengguna memakai `Authorization: Bearer <token>`; perangkat memakai `X-Device-Key`. Keduanya tercatat sebagai skema keamanan di OpenAPI, jadi tombol Authorize di `/docs` bekerja.

## 4. Hak akses **[ada]**

| Sumber daya | ADMINISTRATOR | OPERATOR | MANAJER |
|---|---|---|---|
| Pengguna | tulis | tidak ada | tidak ada |
| Perangkat (daftar) | tulis | baca | tidak ada |
| Pengiriman (daftar, ubah, tutup, pasang perangkat) | tulis | tulis | baca |
| Riwayat, anomali, traceability, dashboard | baca | baca | baca |
| Kalkulator es | ya | ya | ya |
| Nama pengemudi | terlihat | terlihat | disembunyikan (A-22) |

Matriks ini mengikuti SRS FR-02 dan ditegakkan oleh `require_role` (diuji per endpoint); periksa SRS bila ada keraguan.

## 5. Kalkulator es **[ada]**

`POST /ice-calculations` (semua peran login; tanpa penyimpanan apa pun, FR-45)

Request:

```json
{
  "produk": [{"jenis": "Tuna", "berat_kg": 30}, {"jenis": "Cumi", "berat_kg": 20}],
  "suhu_awal_c": 28, "durasi_jam": 1.5, "suhu_luar_c": 30
}
```

`jenis`: Tuna, Cumi, Tongkol, Layang, Udang. Satu `suhu_awal_c` untuk semua produk.

Respons 200 (angka tidak dibulatkan; pembulatan urusan tampilan):

```json
{
  "es_kg": 15.4885, "es_produk_kg": 14.796, "es_luar_kg": 0.6925,
  "berat_produk_kg": 50.0, "rasio_produk_es": 3.228,
  "volume_produk_l": 48.1, "volume_es_l": 28.16, "volume_total_l": 76.26,
  "kapasitas_wadah_l": 200.0, "isi_pct": 38.07,
  "status": "AMAN", "laju_lebur_kg_per_jam": 10.33
}
```

- `status`: `AMAN` (isi sampai 85%), `MENDEKATI BATAS` (sampai 100%), `OVERLOAD` (di atasnya). `OVERLOAD` tetap 200 dengan hasil lengkap.
- `rasio_produk_es` bernilai `null` bila es yang dibutuhkan 0.
- 422: `{"detail": "berat harus lebih dari 0 kg; ...", "errors": ["berat harus lebih dari 0 kg", "..."]}`. Pesan: "berat harus lebih dari 0 kg", "durasi harus lebih dari 0 jam", "jenis produk tidak dikenal: X", "daftar produk tidak boleh kosong". Field yang hilang atau bukan angka memakai 422 bawaan FastAPI.
- Nama field mengikuti istilah `docs/ICE_CALCULATOR.md`; konfirmasikan dengan front-end sebelum dikunci (D-18). Rumus, parameter, dan batas status milik tim Teknik Logistik dan tidak diubah di sini.

## 6. Aturan perubahan kontrak

- Menambah field opsional ke respons: boleh tanpa versi baru.
- Mengubah nama, tipe, atau arti field, atau menghapus field: merusak kompatibilitas, butuh `/api/v2` dan konfirmasi tim.
- Setiap perubahan kontrak memperbarui berkas ini dan tes pada commit yang sama.
