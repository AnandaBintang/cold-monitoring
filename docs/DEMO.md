# DEMO: skenario demo end to end

Skenario ini memperagakan hal yang membedakan sistem ini dari pencatat suhu biasa: data dari perangkat yang sempat offline tiba terlambat, tetap ditampilkan menurut waktu ukur, dan memicu analisis ulang. Seluruhnya berjalan lewat API, sama seperti klien sungguhan.

**Peringatan.** Label `Normal` dan `Anomali` pada demo berasal dari model sintetis hasil `ml/synthetic.py`. Demo hanya memperagakan alur. Jangan menyebut hasilnya sebagai kinerja deteksi (lihat `ml/README.md`).

## Persiapan (sekali)

Dengan lingkungan Python dan PostgreSQL seperti di README. Semua perintah di halaman ini dijalankan dari folder `backend/`.

```bash
export DATABASE_URL=postgresql+psycopg://coldchain:coldchain@localhost:5432/coldchain
alembic upgrade head

# Model demo (sintetis, hanya uji pipeline)
python -m ml.synthetic --out ml/datasets/synthetic_demo.csv --shipments 6 --seed 42
python -m ml.train --dataset ml/datasets/synthetic_demo.csv --version demo
export MODEL_PATH=ml/models/dt-demo.joblib

# Administrator awal (kata sandi diisi sendiri)
python -m tools.seed --admin-password <kata sandi admin>

# API di terminal lain, dengan variabel yang sama
uvicorn app.main:app
```

`tools.seed` juga membuat perangkat `IOT-001` dan pengiriman `SHP-2026-001`; demo tidak memakainya dan membuat perangkat serta pengiriman sendiri, jadi aman dijalankan berulang.

## Menjalankan

```bash
python -m tools.demo --admin-password <kata sandi admin>
```

Opsi: `--url` (bawaan `http://localhost:8000`), `--admin-user` (bawaan `admin`). Worker dijalankan otomatis dua kali (`python -m app.worker --once`) memakai `MODEL_PATH`.

## Apa yang terjadi dan apa yang perlu ditunjukkan

| Langkah | Kejadian | Yang ditunjukkan |
|---|---|---|
| 1 | Login admin, daftarkan perangkat, buat pengiriman, pasang perangkat | Kredensial perangkat dibuat acak dan tampil sekali; skrip tidak mencetaknya |
| 2 | 30 pengukuran sepanjang 6 jam terakhir dikirim sekaligus, seolah perangkat baru kembali online | `measured_at` dan `received_at` berbeda sekitar 6 jam, keduanya disimpan dan ditampilkan terpisah. Belum ada label |
| 3 | Worker menganalisis | Setiap pengukuran mendapat `Normal` atau `Anomali` beserta versi model |
| 4 | 3 pengukuran lama menyela di tengah, dikirim belakangan | Urutan tetap menurut waktu ukur. Analisis dihitung ulang sejak titik data terlambat tertua (jumlah pengukuran yang dianalisis ulang dicetak). Jumlah hasil tetap sama dengan jumlah pengukuran, tanpa baris ganda |
| 5 | Ringkasan dashboard | "Diukur pada" dan "Diterima server pada" berdampingan, ditambah keterlambatan. Pengukuran terkini ditentukan waktu ukur, bukan urutan tiba |
| 6 | Kalkulator es | Hasil tanpa menyimpan apa pun; kasus Tuna 30 kg dan Cumi 20 kg memberi 15,49 kg es, AMAN |

Contoh keluaran dari satu eksekusi nyata (model sintetis; angka label dapat berbeda antar eksekusi karena data demo memakai waktu saat ini):

```
== 2. Perangkat offline: data tertumpuk 6 jam, baru terkirim sekarang
Terkirim 30 pengukuran; diterima 30, duplikat 0, ditolak 0.
Contoh: diukur pada 2026-12-13T10:45:20Z, diterima server pada 2026-12-13T16:45:20Z (tertunda 6 jam 00 menit).
== 4. Data terlambat menyela
Dihitung ulang sejak 2026-12-13T13:00:20Z: 16 pengukuran dianalisis ulang; label berubah pada 1.
Jumlah hasil = jumlah pengukuran: ya.
```

## Variasi untuk presentasi

- **Kirim ulang (retry):** jalankan `python -m tools.simulator` (lihat README) untuk memperlihatkan idempotensi: batch yang dikirim ulang masuk `duplicates`, tanpa baris baru.
- **Data cacat:** simulator menyisipkan item cacat; hanya item itu yang ditolak, bukan seluruh batch.
- **Swagger:** buka `http://localhost:8000/docs`, tekan Authorize dengan token dari `/auth/login`, lalu telusuri `/shipments/{id}/measurements` dan `/shipments/{id}/traceability`.

## Pemecahan masalah

| Gejala | Penyebab | Perbaikan |
|---|---|---|
| `Model tidak ditemukan` | `MODEL_PATH` belum diatur di terminal ini | Ekspor `MODEL_PATH` seperti di Persiapan |
| `API tidak terjangkau` | `uvicorn` belum jalan atau port berbeda | Jalankan API, atau pakai `--url` |
| `HTTP 401 pada /auth/login` | Kata sandi admin tidak sama dengan yang dipakai saat `tools.seed` | Gunakan kata sandi yang sama. `tools.seed` tidak mengubah admin yang sudah ada |
| `Worker gagal` | Model tidak cocok dengan definisi fitur, atau database tidak terjangkau | Latih ulang model dengan `ml.train`; cek `DATABASE_URL` |
