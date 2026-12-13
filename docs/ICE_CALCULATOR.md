# ICE_CALCULATOR: Kalkulator Kebutuhan Es (M9)

FR-42 sampai FR-45. Bukan AI. Rumus dan parameter dimiliki tim Teknik Logistik; tim developer hanya mengimplementasikan dan menguji. Jangan mengubah rumus, parameter, atau status tanpa konfirmasi mereka, dan jangan menilai ketepatan fisiknya.

Perhitungan tanpa status: tidak ada tabel, tidak ada penyimpanan hasil (FR-45), tidak menyentuh data sensor. Hasil adalah perkiraan sebelum pengiriman, bukan ukuran kondisi selama perjalanan.

## 1. Masukan

- Daftar produk: `jenis` (Tuna, Cumi, Tongkol, Layang, Udang) dan `berat_kg`.
- Satu `suhu_awal_c` untuk semua produk.
- `durasi_jam`.
- `suhu_luar_c`.

Validasi: `berat_kg` harus lebih dari 0 ("berat harus lebih dari 0 kg"), `durasi_jam` harus lebih dari 0 ("durasi harus lebih dari 0 jam"), jenis di luar lima jenis ditolak. Kegagalan validasi: 422. Batas rentang lain belum ditetapkan (D-17).

## 2. Parameter (`IceModelParams`)

Disimpan sebagai konstanta terpusat di satu tempat (`services/ice_calculator.py`), supaya mudah diganti tanpa mengubah rumus. Sumber: tim Teknik Logistik.

| Parameter | Nilai |
|---|---|
| cp (kJ/kg.K), densitas (kg/L) | Tuna 3,43 dan 1,05; Cumi 3,68 dan 1,03; Tongkol 3,45 dan 1,04; Layang 3,50 dan 1,04; Udang 3,60 dan 1,02 |
| Wadah | 200 L; dimensi dalam 0,90 x 0,56 x 0,54 m (asumsi, belum diukur, D-16) |
| U (W/m2.K), A (m2) | 0,552 dan 2,585 |
| Kerapatan curah es | 0,55 kg/L |
| Kalor lebur es basah (0 derajat C) | 334 kJ/kg |
| Batas status | AMAN sampai 85%; MENDEKATI BATAS sampai 100%; di atasnya OVERLOAD |

## 3. Rumus

```
Qf     = jumlah( berat * cp * max(0, suhu_awal) )                 [kJ]
Qtrans = U * A * max(0, suhu_luar) * durasi_jam * 3600 / 1000     [kJ]
es_kg  = (Qf + Qtrans) / 334
es_produk = Qf / 334        es_luar = Qtrans / 334
volume_L  = jumlah( berat / densitas ) + es_kg / 0,55
isi_pct   = volume_L / 200 * 100
status    = AMAN bila isi_pct <= 85; MENDEKATI BATAS bila <= 100; selain itu OVERLOAD
laju_lebur_kg_per_jam = es_kg / durasi_jam
```

Tidak ada faktor cadangan. Rasio ikan terhadap es dan volume produk dan es ikut ditampilkan (FR-44). `OVERLOAD` bukan galat: hasil tetap dikembalikan beserta statusnya.

Rumus di atas sudah dihitung ulang terhadap kasus A sampai F di bawah dan cocok, dengan satu catatan pembulatan pada kasus B.

## 4. Kasus uji

Uji otomatis memakai angka berikut. Toleransi perbandingan 0,01 kg dan 0,1 persen.

| Kasus | Masukan | Keluaran |
|---|---|---|
| A | Tuna 30 kg dan Cumi 20 kg, 28 C, 1,5 jam, luar 30 C | 15,49 kg (14,80 produk, 0,69 luar); isi 38,1%; AMAN |
| B | Udang 40 kg, 25 C, 8 jam, luar 32 C | 14,71 kg; isi 33,0% |
| C | Layang 20 kg, -1 C, 2 jam, luar 28 C | 0,86 kg; isi 10,4% |
| D | Tongkol 100 kg dan Tuna 40 kg, 30 C, 6 jam, luar 30 C | 46,08 kg; isi 109,0%; OVERLOAD |
| E | Tuna 80 kg, 28 C, 4 jam, luar 30 C | 24,85 kg; isi 60,7%; AMAN |
| F | Tuna 120 kg, 28 C, 4 jam, luar 30 C | 36,35 kg; isi 90,2%; MENDEKATI BATAS |
| G | Berat produk 0 kg | Galat: berat harus lebih dari 0 kg |
| H | Durasi 0 jam | Galat: durasi harus lebih dari 0 jam |

Catatan pembulatan kasus B: nilai eksak rumus adalah 14,7157 kg. Dokumen sumber menulis 14,71 (dipotong), pembulatan biasa memberi 14,72. Selisih 0,01 masuk toleransi. Sampaikan ke tim Teknik Logistik bila angka resmi harus tepat.

## 5. Hal yang belum diputuskan

- A-24 (sebelumnya D-15): mockup antarmuka menampilkan 13,1 kg untuk kasus yang sama dengan kasus A (rumus memberi 15,49 kg). Implementasi memakai rumus; masih perlu konfirmasi tim Teknik Logistik.
- D-16: dimensi wadah belum diukur.
- D-17: batas rentang masukan selain berat dan durasi.
- D-18: tempat perhitungan; usulan server lewat `POST /api/v1/ice-calculations`.

## 6. Implementasi

- `app/services/ice_calculator.py`: `validate(...)` dan `calculate(...)`, fungsi murni tanpa `Session`.
- `app/schemas/ice_calculator.py` dan `app/api/ice_calculations.py`.
- `tests/test_ice_calculator.py`: kasus A sampai H, ditambah satu uji bahwa suhu awal di bawah 0 tidak menghasilkan kalor negatif (kasus C).
- Akses: semua peran yang sudah login (FR-42 bergantung pada FR-01).
