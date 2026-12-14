# Lembar keputusan untuk tim

Dibuat 14 Desember 2026. Tujuannya satu: tim bisa menjawab dalam satu rapat singkat, tanpa harus membaca seluruh dokumen. Rujukan lengkap ada di `docs/DECISIONS.md`.

Sistem sudah berjalan dari ujung ke ujung (penerimaan data, deteksi, dashboard, kalkulator es, laporan CSV). Yang menghambat sekarang bukan kode, tetapi **data dan angka dari tim lain**, terutama batas suhu per komoditas dan data nyata untuk model.

## Bagian 1. Sudah dipilih, mohon dikonfirmasi

Semuanya dipilih oleh satu anggota tim (Ananda Bintang) pada 14 Desember 2026, sesuai usulan pengembang. Tim cukup menjawab "setuju" atau "ubah menjadi ...".

| Kode | Keputusan yang dipakai sekarang | Yang perlu menjawab | Bila tim tidak setuju | Jawaban tim |
|---|---|---|---|---|
| A-19 | Perangkat mengirim lewat HTTPS REST | Tim perangkat keras | Bila MQTT: perlu broker dan jembatan ke layanan yang sama | |
| A-20 | Jam perangkat lebih cepat dari server: data disimpan dan diberi tanda, bukan ditolak | Tim | Bila ditolak: data dari perangkat berjam salah hilang | |
| A-21 | Data terlambat untuk pengiriman yang sudah selesai diterima bila waktu ukurnya dalam masa pemasangan | Tim | Bila ditolak: data sah dari perangkat offline bisa hilang | |
| A-22 | Nama pengemudi disembunyikan dari Manajer | Tim | Ubah tampilan dan aturan API; perhatikan UU PDP | |
| A-23 | Data dan log audit tidak dihapus otomatis untuk sementara | Tim | Bila ada batas (mis. 1 tahun): perlu fitur pembersihan atau pengarsipan | |
| A-24 | Kalkulator memakai hasil rumus (15,49 kg untuk kasus A: Tuna 30 kg dan Cumi 20 kg, 28 C, 1,5 jam, luar 30 C), bukan 13,1 kg pada mockup | Teknik Logistik | Bila mockup benar: rumus atau parameter kami keliru dan perlu dikoreksi | |
| A-25 | Koordinat GPS opsional dari perangkat; peta hanya menggambar titik valid | Tim perangkat keras | Bila wajib: item tanpa koordinat ditolak | |
| A-26 | Label model berasal dari aturan batas suhu per komoditas dari Teknik Logistik | Tim ML dan Teknik Logistik | Bila label ahli atau data pilot: butuh data nyata dan waktu orang | |
| A-17 | Dashboard di repository ini, folder `frontend/` (Vite, React, TypeScript) | Tim | Bila dipisah repository: pindahkan folder, kontrak API tetap sama | |
| A-18 | Laporan CSV untuk orang awam: judul Indonesia, waktu WIB, keterlambatan dalam kata | Tim | Format bisa diubah tanpa menyentuh data | |
| A-27 | Tes end-to-end memakai Playwright (dev dependency, unduhan Chromium sekitar 590 MB di komputer pengembang) | Tim | Tanpa tes ini alur login, peran, dan unduhan hanya diuji manual | |
| A-28 | Di tampilan, `Normal` bernama "Aman" dan `Anomali` bernama "Perlu dicek", mengikuti prototipe tim; API dan model tidak berubah | Tim | Bila ingin tetap Normal/Anomali: ganti teks di satu berkas (`lib/domain.ts` dan `components/ui.tsx`) | |
| A-29 | Mode demo (Admin) mengirim data sungguhan lewat alat contoh; font dipasang dari paket, tanpa Google Fonts | Tim | Bila Mode demo tidak diinginkan di produksi: sembunyikan tombolnya lewat satu pengaturan build | |
| A-06 | `measured_at` tanpa zona waktu ditolak per item | Tim perangkat keras | Bila perangkat tidak bisa menyertakan zona: perlu aturan baru | |

Catatan tentang A-26: karena label dibuat dari aturan, model hanya akan mempelajari aturan itu. Laporan tidak boleh menyebut model "lebih pintar" dari aturan, dan metrik dari data sintetis tidak boleh dilaporkan sebagai kinerja.

## Bagian 2. Perlu jawaban dari tim lain

Ini tidak bisa saya putuskan sendiri karena butuh angka atau fakta dari pihak yang memilikinya.

| Kode | Pertanyaan | Siapa yang menjawab | Mengapa penting | Sementara ini |
|---|---|---|---|---|
| D-14 | Berapa batas suhu normal (min dan maks, dan bila ada, batas laju kenaikan) untuk tiap komoditas: Tuna, Cumi, Tongkol, Layang, Udang, dan lainnya? | Teknik Logistik | **Syarat pelabelan (A-26).** Tanpa angka ini model nyata tidak bisa dilatih | Model hanya dari data sintetis untuk menguji pipeline |
| D-21 | Seberapa sering sensor membaca (mis. tiap menit) dan berapa pengukuran yang bisa disimpan buffer perangkat saat offline? | Tim perangkat keras | Menentukan apakah batas 100 item per kiriman cukup. Contoh: bila 1 bacaan per menit dan offline 6 jam, perangkat mengirim 4 batch | Batas 100 item per permintaan |
| D-16 | Berapa dimensi wadah sebenarnya: luas permukaan dan volume efektif (sekarang diasumsikan kapasitas 200 L)? | Teknik Logistik | Mengubah kebutuhan es dan status AMAN, MENDEKATI BATAS, OVERLOAD | Parameter asumsi, bisa diganti tanpa ubah kode |
| D-17 | Berapa rentang masukan yang wajar di kalkulator (berat maksimum, durasi maksimum, rentang suhu)? | Teknik Logistik | Mencegah masukan tidak masuk akal | Hanya berat dan durasi yang harus lebih dari nol |
| Komoditas | Apakah "hasil laut" perlu masuk Proposal? Daftar kalkulator (Tuna, Cumi, Tongkol, Layang, Udang) berbeda dari daftar di Proposal | Tim | Konsistensi dokumen | Daftar kalkulator dipakai apa adanya |
| Data nyata | Kapan ada data sensor nyata (uji pilot) dan siapa yang mencatat kejadian seperti pintu dibuka atau pendingin mati? | Tim perangkat keras dan Logistik | Tanpa data nyata, kinerja model tidak bisa dinilai | Hanya data sintetis |
| T-72 | Kapan perangkat atau emulator dari tim hardware bisa diuji dengan API ini? Mohon baca `docs/DEVICE_CONTRACT.md` dulu | Tim perangkat keras | Memastikan perangkat benar-benar menandai data terkirim hanya dari `accepted` dan `duplicates`, dan mengirim ulang seluruh batch saat 503 | Klien referensi dan kontrak sudah teruji; perangkat nyata belum |

Tiga keputusan teknis berikut cukup dikonfirmasi, usulan pengembang sudah berjalan: D-05 (hasil deteksi versi model lama tetap disimpan, tampilan memakai yang terbaru), D-13 (satu worker yang polling antrean job), D-18 (kalkulator dihitung di server).

## Bagian 3. Hal yang perlu diketahui sebelum dipakai sungguhan

- Hasil deteksi saat ini berasal dari model sintetis. Jangan tampilkan sebagai deteksi yang akurat.
- Uji beban dijalankan di satu laptop (lihat `docs/LOAD_TEST.md`); belum di server tujuan. Panduan deployment (`docs/DEPLOYMENT.md`) belum dicoba di server Linux sungguhan.
- Server tidak bisa memberi peringatan saat perangkat offline; data baru terlihat setelah dikirim (batasan bawaan, bukan kekurangan kode).
- SRS dan SDD ada di luar repository ini dan belum disinkronkan dengan perubahan terakhir (halaman Administrasi dan Kalkulator Es, format CSV, dan keputusan di atas).
