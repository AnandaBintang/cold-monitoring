# Tes end-to-end (Playwright)

Tes ini menjalankan peramban Chromium sungguhan terhadap frontend (Vite), backend (uvicorn) dan PostgreSQL sungguhan. Tidak ada *mock* API. Keputusan: A-27 di `docs/DECISIONS.md`.

## Prasyarat

1. PostgreSQL berjalan dan dapat dihubungi. Bawaan: `127.0.0.1:5433`, pengguna `coldchain`. Contoh dengan Docker (sementara, hapus setelah selesai):
   ```bash
   docker run -d --name coldchain-e2e-db -e POSTGRES_USER=coldchain -e POSTGRES_PASSWORD=coldchain -p 127.0.0.1:5433:5432 postgres:16
   ```
2. `backend/.venv` sudah dibuat dan dependency backend terpasang (lihat README root).
3. Model demo ada di `backend/ml/models/dt-demo.joblib` (lihat `docs/DEMO.md`, bagian Persiapan). Model ini sintetis; tes hanya memeriksa alur, bukan mutu deteksi.
4. Sekali saja: `npm install` lalu `npx playwright install chromium` (unduhan sekitar 590 MB ke cache pengguna).

## Menjalankan

```bash
cd frontend
npm run test:e2e
```

Variabel opsional: `E2E_DATABASE_URL` (nama database wajib berakhiran `_e2e`; **database itu dihapus dan dibuat ulang setiap kali**), `E2E_ADMIN_PASSWORD`, `MODEL_PATH`. Port yang dipakai: API 8765, frontend 5174, supaya tidak bentrok dengan server pengembangan.

## Cara kerja

`playwright.config.ts` menyalakan backend lewat `e2e/start-backend.sh` (membuat ulang database, migrasi, membuat Administrator) dan Vite. `e2e/global-setup.ts` lalu menjalankan skenario demo (`tools.demo`) untuk mengisi pengiriman dan hasil deteksi, serta membuat satu Operator dan satu Manajer uji.

## Yang dicakup

Login gagal dan berhasil, pengalihan ke halaman tujuan, keluar; pembatasan peran (Manajer tanpa Pengaturan, tanpa tombol buat, tanpa tanda sampai, tanpa nama sopir; Mode demo hanya Administrator); mendaftarkan alat dengan kunci sekali tampil, membuat pengiriman dengan alat, mengubah, menandai sampai (batal lalu konfirmasi), menonaktifkan alat dan riwayat aktivitas; daftar pengiriman dengan banner dan kartu; detail (grafik dengan segitiga anomali, kejadian, ganti rentang, tabel dengan dua label waktu, tooltip); laporan (ringkasan, riwayat kiriman alat, unduh CSV); kalkulator es; Mode demo terhadap API sungguhan (tersimpan, dobel, rusak, alat palsu); panduan pengguna baru; skenario terpandu sampai langkah terakhir (termasuk pindah ke dashboard dan detail).

## Belum dicakup

Peta jalur GPS (data demo tidak membawa koordinat), filter rentang waktu khusus, penonaktifan pengguna, dan peramban selain Chromium.
