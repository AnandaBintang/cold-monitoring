# Kontrak untuk perangkat (tim perangkat keras)

Ringkasan perilaku yang harus dipenuhi perangkat saat mengirim data ke server. Rincian field dan kode alasan ada di `docs/API.md` bagian 2. Contoh yang bisa dijalankan dan sudah diuji: `backend/tools/device_client.py` (tesnya di `backend/tests/test_device_client.py`).

Dokumen ini adalah usulan kontrak (A-03, A-19) dan **belum dikonfirmasi dengan tim perangkat keras**. Ini sekaligus daftar periksa untuk T-72.

## 1. Gambaran satu kalimat

Simpan setiap pembacaan di antrean lokal; kirim dalam batch; hapus dari antrean hanya yang server akui; bila ragu, kirim ulang, karena mengirim ulang itu aman.

## 2. Yang dikirim

`POST https://<server>/api/v1/measurements` dengan header `X-Device-Key: <kredensial perangkat>`, isi JSON:

```json
{"device_id": "IOT-001", "shipment_id": "SHP-2026-001",
 "measurements": [{"event_id": "IOT-001-0000000042",
                   "measured_at": "2026-12-14T08:15:00+07:00",
                   "temperature": 3.2, "humidity": 75.4}]}
```

- Paling banyak **100 item** per permintaan (lebih dari itu: 413).
- `event_id`: dibuat **sekali** saat pembacaan disimpan, unik per perangkat, dan **tidak berubah** pada pengiriman ulang. Contoh: nomor urut yang tersimpan di memori tidak mudah hilang. Jangan membuatnya dari waktu pengiriman.
- `measured_at`: waktu **pengukuran**, bukan waktu pengiriman, **dengan zona waktu** (`Z` atau `+07:00`). Tanpa zona waktu, item ditolak (A-06). Bila perangkat tidak punya jam yang tepercaya, bicarakan dengan tim server, jangan menebak.
- Wajib: `event_id`, `measured_at`, `temperature`. Opsional: `humidity`, `vibration`, `light_lux`, `latitude`, `longitude` (koordinat harus dikirim berpasangan; A-25).

## 3. Cara membaca balasan

| Balasan | Yang harus dilakukan perangkat |
|---|---|
| **200** | Baca tiga daftar. Hapus dari antrean **hanya** `event_id` di `accepted` dan `duplicates`. Item di `rejected`: cacat, jangan kirim ulang apa adanya; simpan alasannya untuk diperiksa. Item yang **tidak tercantum di ketiganya tetap di antrean** dan dikirim lagi. |
| **503** | Tidak ada item yang diakui. Tunggu, lalu kirim ulang **seluruh batch yang sama**. |
| Jaringan putus, batas waktu, balasan terpotong, atau 5xx lain | Hasil tidak diketahui (server mungkin sudah menyimpan). Perlakukan seperti 503: kirim ulang seluruh batch yang sama. Aman: yang sudah tersimpan akan dibalas `duplicates`. |
| **413** | Batch terlalu besar. Kecilkan jumlah item lalu coba lagi. |
| **401, 403** | Kredensial salah atau dinonaktifkan, atau perangkat tidak terpasang pada pengiriman itu. **Bukan masalah sementara.** Berhenti mengirim, jangan membuang data, dan tandai agar teknisi memeriksa. |
| **422** | Payload tidak terbaca: bug di firmware. Berhenti dan jangan membuang data. |

Jangan pernah menganggap sebuah item diterima hanya karena permintaannya "tidak error". Hanya `accepted` dan `duplicates` yang berarti aman.

## 4. Jeda antar percobaan

Jeda eksponensial dengan jitter acak (mis. 2, 4, 8, ... detik, batas atas 5 menit, dikalikan 0,5 sampai 1). Jitter mencegah banyak perangkat yang kembali online bersamaan mengetuk server di detik yang sama. Antrean tidak boleh dibuang karena percobaan gagal berkali-kali; perangkat cukup mencoba lagi nanti.

## 5. Antrean lokal

- Harus tahan mati listrik: tulis ke penyimpanan non-volatil **sebelum** mengirim, hapus **sesudah** mendapat balasan 200 yang mengakui.
- Kirim yang tertua dulu. Urutan di server ditentukan `measured_at`, jadi data terlambat tidak merusak riwayat.
- Kapasitas buffer menentukan berapa lama perangkat bisa offline tanpa kehilangan data. Angkanya belum diketahui (D-21).

## 6. Yang sudah diuji pada klien referensi

Terhadap API sungguhan dengan penyuntikan kegagalan (11 tes otomatis):

| Situasi | Hasil |
|---|---|
| 250 pembacaan, 3 batch | Semua terkirim, antrean kosong |
| 503 berulang | Batch yang sama dikirim ulang utuh, jeda naik |
| **Server sudah menyimpan tetapi balasan hilang** | Dikirim ulang, dibalas `duplicates`, antrean kosong, **tidak ada baris ganda** di database |
| Jaringan putus | Tidak ada data hilang |
| Percobaan habis | Antrean tetap utuh; sinkronisasi berikutnya mengirim semuanya |
| Item hilang dari daftar balasan | Tidak dianggap diterima; dikirim lagi |
| Item cacat | Masuk `rejected` dengan alasan, tidak dikirim ulang |
| Kredensial salah (401) | Berhenti, data utuh, tanpa mengetuk server berulang |
| 413 | Batch dikecilkan lalu terkirim |
| Perangkat mati dan hidup lagi | Antrean utuh, `event_id` tidak berulang |

Diuji juga lewat HTTP sungguhan: server dimatikan (250 pembacaan tetap di antrean), dinyalakan (3 permintaan mengirim 250), lalu pengiriman ulang tidak menambah baris (250 baris, 250 `event_id` berbeda).

## 7. Yang belum diketahui

- Apakah perangkat nyata atau emulator tim hardware berperilaku sama (T-72): belum diuji.
- Frekuensi baca dan kapasitas buffer (D-21), dan sumber serta format GPS (D-22).
- Protokol final bila bukan HTTPS REST (D-03; sementara A-19).
