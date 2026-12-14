# Frontend

Dashboard web Smart Cold Chain Monitoring. Vite, React 18, TypeScript.

Aturan: tidak mengimpor kode Python, bicara ke backend hanya lewat API, tipe dibangkitkan dari `../docs/openapi.json` (`npm run gen:api`). Keputusan tumpukan: A-17 di `docs/DECISIONS.md`.

## Perintah

```bash
npm install
npm run dev        # server pengembangan, /api diteruskan ke VITE_API_PROXY
npm test           # vitest
npm run test:e2e   # Playwright; butuh PostgreSQL dan model demo, lihat e2e/README.md
npm run build      # tsc --noEmit lalu vite build
npm run gen:api    # bangkitkan src/api/schema.d.ts
```

## Konfigurasi

| Variabel | Fungsi |
|---|---|
| `VITE_API_URL` | Alamat API untuk build produksi. Kosong berarti satu origin (di belakang reverse proxy). Bila diisi, tambahkan origin dashboard ke `CORS_ORIGINS` di backend |
| `VITE_API_PROXY` | Target proxy pengembangan, bawaan `http://localhost:8000` |

Tidak ada rahasia di kode. Token masuk disimpan di `sessionStorage` (hilang saat tab ditutup).

## Struktur

```
src/api/        klien openapi-fetch, pesan error, unduhan berkas, schema.d.ts (hasil bangkitan)
src/auth/       konteks login, peran, kedaluwarsa sesi
src/components/ layout dan penjaga rute, tabel, grafik suhu, peta, komponen dasar
src/lib/        format waktu dan status, pengambilan data, halaman kursor
src/pages/      login, dashboard, pengiriman, detail, anomali, kalkulator es, administrasi
```

## Ketentuan tampilan

- Setiap waktu pengukuran selalu berpasangan dengan "Diukur pada" dan "Diterima server pada"; data tertunda lebih dari 5 menit diberi tanda "Data tertunda".
- Status ditampilkan sebagai teks dan simbol (Normal, Anomali, Belum dianalisis), bukan warna saja. Titik anomali pada grafik berbentuk segitiga.
- Pengukuran yang belum dianalisis tidak pernah ditampilkan sebagai Normal.
- Menu Administrasi hanya untuk Administrator; server tetap menjadi penjaga yang sebenarnya.

## Belum dicakup

Tes end-to-end otomatis belum ada; tampilan baru diperiksa manual terhadap backend dengan data demo.
