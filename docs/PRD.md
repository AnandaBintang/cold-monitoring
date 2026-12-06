# PRD: Smart Cold Chain Monitoring (sisi Informatika)

Versi 1.0. Sumber: Proposal, SRS v1.1, SDD v1.1, dan `CONTEXT.md` proyek. Bila ada perbedaan, SRS dan keputusan tim menang.

## 1. Masalah

Kapal dan armada pengangkut komoditas sensitif suhu sering melewati area tanpa jaringan. Selama itu tidak ada yang tahu apakah suhu muatan naik. Data yang direkam perangkat baru sampai ke server setelah koneksi pulih, kadang ratusan pengukuran sekaligus dan tidak berurutan. Sistem yang menganggap "data yang baru masuk" sama dengan "kondisi terkini" akan menampilkan gambaran yang salah.

## 2. Tujuan

1. Menerima data sensor dari perangkat IoT, baik satu per satu maupun *batch* setelah offline, tanpa kehilangan dan tanpa duplikasi.
2. Menyimpan waktu pengukuran asli dan waktu penerimaan server secara terpisah.
3. Menandai setiap pengukuran sebagai `Normal` atau `Anomali` dengan Decision Tree di server.
4. Menyajikan histori, grafik, dan log anomali per Shipment ID melalui dashboard web.
5. Membantu operator memperkirakan kebutuhan es sebelum pengiriman (kalkulator es, bukan AI).

## 3. Pengguna

| Peran | Kebutuhan utama |
|---|---|
| `ADMINISTRATOR` | Kelola pengguna dan perangkat. Akses semua halaman. |
| `OPERATOR` | Daftarkan dan tutup pengiriman, pasang perangkat, pantau, pakai kalkulator es. |
| `MANAJER` | Lihat ringkasan, histori, laporan. Nama pengemudi disembunyikan (keputusan terbuka D-09). |
| Perangkat IoT | Mengirim pengukuran dengan kredensial perangkat. Bukan pengguna manusia. |

## 4. Cakupan

### Termasuk
- Penerimaan pengukuran tunggal dan batch, validasi, deduplikasi, acknowledgment per item.
- Autentikasi perangkat dan pengguna, pembatasan peran.
- Registrasi pengiriman dan perangkat, pemasangan perangkat ke pengiriman.
- Deteksi anomali suhu (Decision Tree), pemrosesan ulang untuk data terlambat.
- Dashboard: kartu ringkasan, grafik suhu dan kelembapan menurut `measured_at`, log anomali, peta bila koordinat valid tersedia.
- *Traceability* per Shipment ID dan laporan.
- Kalkulator kebutuhan es (FR-42 sampai FR-45), tanpa penyimpanan.

### Tidak termasuk
Estimasi sisa masa simpan; klasifikasi `Normal`/`Peringatan`/`Kritis`; alert *real-time* saat perangkat offline; kontrol pendingin dari server; firmware; pembayaran, akuntansi, ERP; notifikasi; klaim skala industri.

## 5. Prinsip produk

- Sistem tidak melihat apa pun saat perangkat offline. Semua tampilan menyebut waktu dengan label yang jelas: "diukur pada" dan "diterima server pada".
- Data yang baru diterima tidak otomatis menjadi pengukuran terkini bila `measured_at`-nya lebih lama.
- Status deteksi hanya dua: `Normal` dan `Anomali`. Status tidak dinyatakan dengan warna saja (NFR-13).
- Gangguan pada modul deteksi tidak boleh menghentikan penerimaan data.

## 6. Kebutuhan fungsional (ringkas)

Teks lengkap ada di SRS v1.1. Tabel ini hanya peta untuk agent.

| Kelompok | FR | Modul |
|---|---|---|
| Autentikasi dan peran | FR-01, FR-02 | M1 |
| Kelola pengguna | FR-03 | M2 |
| Pengiriman dan perangkat | FR-04 sampai FR-08 | M3 |
| Penerimaan data | FR-09 sampai FR-22 | M4 |
| Deteksi anomali | FR-23 sampai FR-30 | M5 |
| Dashboard | FR-31 sampai FR-37 | M6 |
| *Traceability* dan laporan | FR-38 sampai FR-41 | M7 |
| Kalkulator es | FR-42 sampai FR-45 | M9 |
| Audit dan logging | NFR-08 | M8 |

## 7. Kebutuhan non-fungsional yang paling memengaruhi kode

| NFR | Inti | Dampak |
|---|---|---|
| NFR-01 | Permintaan hingga 100 item direspons dalam waktu wajar | Batas batch 100, satu transaksi per permintaan |
| NFR-04 | Hasil deteksi tersedia di dashboard dalam 1 menit setelah data diterima | Interval polling *worker* kurang dari 1 menit |
| NFR-05, 06, 07 | Autentikasi, HTTPS, rahasia di luar kode | `X-Device-Key`, `.env`, TLS saat deploy |
| NFR-09 | Pesan error tidak membocorkan detail internal | Pesan umum ke klien |
| NFR-16 | Gangguan deteksi tidak menghentikan penerimaan | Deteksi lewat *job queue* terpisah |
| NFR-17 | Aman terhadap retry dan permintaan terputus | Idempotensi, transaksi |
| NFR-21 | Setiap hasil mencatat versi model | `detection_results.model_version` |
| NFR-22 | Istilah dan nama field konsisten | Lihat AGENTS.md bagian 6 |

## 8. Ukuran keberhasilan

Dapat diperiksa tanpa mengarang angka:
- Semua tes otomatis lulus di PostgreSQL asli.
- Simulator offline: batch acak, retry, dan item cacat menghasilkan jumlah baris yang tepat dan satu *job* terdorong ke `from_measured_at` paling awal.
- Data terlambat yang menyela data lama memicu pemrosesan ulang tanpa baris hasil ganda.
- Dashboard memisahkan "diukur" dan "diterima" di semua tampilan.
- Evaluasi model dilaporkan dengan *confusion matrix*, *precision*, *recall*, F1 dari dataset yang terdokumentasi. Tidak ada angka akurasi sebelum eksperimen dijalankan.

## 9. Risiko dan keterbatasan yang dinyatakan

- Label Decision Tree belum punya sumber data final. Bila label dibuat dari ambang yang sama dengan aturan pembanding, model mungkin hanya meniru aturan itu. Keterbatasan ini ditulis di laporan evaluasi.
- Standar suhu per komoditas belum ditetapkan tim.
- Dimensi wadah dan sebagian parameter kalkulator es masih asumsi tim Teknik Logistik.
- Protokol perangkat (HTTPS REST atau MQTT) belum diputuskan dengan tim perangkat keras. Kontrak awal memakai HTTPS REST.

Daftar lengkap keputusan terbuka: `docs/DECISIONS.md`.
