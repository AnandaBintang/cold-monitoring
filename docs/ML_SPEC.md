# ML_SPEC: Deteksi Anomali Suhu

Modul M5, FR-23 sampai FR-30. Dikerjakan setelah ingest stabil (sudah) dan setelah keputusan sumber label diambil (A-26).

Keluaran model hanya dua: `Normal` dan `Anomali`. Tidak ada estimasi masa simpan, tidak ada tingkat risiko tiga kelas.

## 1. Apa yang model lakukan

Untuk setiap pengukuran valid, model menerima fitur dari pengukuran itu dan pendahulunya (menurut `measured_at`), lalu mengeluarkan satu label. Hasil disimpan di `detection_results` dengan `measurement_id`, `label`, `model_version`, `analyzed_at`. Data sensor mentah tidak diubah.

Decision Tree adalah *supervised learning*. Tanpa label, tidak ada yang dilatih. Karena itu pertanyaan pertama bukan "parameter apa yang dipakai" tetapi "dari mana label berasal".

## 2. Sumber label (diputuskan: aturan domain, A-26)

Keputusan 2026-12-14: label berasal dari aturan domain, yaitu batas suhu per komoditas dari tim Teknik Logistik. Angka batasnya belum diterima (D-14), jadi pelabelan nyata belum bisa dijalankan. Karena label dibuat dari aturan, model berisiko hanya mempelajari aturan yang sama; laporan tidak boleh mengklaim model lebih baik dari aturan itu. Opsi lain di bawah tetap dicatat sebagai pembanding.

Pilihan yang masuk akal, dari yang paling kuat ke yang paling lemah:

| Opsi | Keterangan | Keterbatasan yang wajib dicantumkan di laporan |
|---|---|---|
| Label oleh ahli | Tim Teknik Logistik menandai segmen data pengujian nyata sebagai normal atau anomali | Butuh waktu dan data nyata |
| Label dari kejadian yang dicatat | Pengukuran dalam jendela kejadian (pintu dibuka, pendingin mati) yang tercatat di eksperimen diberi `Anomali` | Bergantung pada kualitas catatan |
| Label dari aturan domain | Misalnya suhu keluar dari batas komoditas atau laju perubahan melebihi batas | Model berisiko hanya mempelajari aturan itu; tidak boleh diklaim lebih baik dari aturan |
| Data sintetis | Dibangkitkan dengan simulator untuk menguji pipeline | Hanya untuk menguji kode. Angka evaluasi dari data sintetis tidak boleh dilaporkan sebagai kinerja model |

Aturan keras:
- Angka batas suhu pada contoh dokumen (misalnya -19 ke -18 derajat) adalah ilustrasi, bukan standar. Satu ambang tidak berlaku untuk semua komoditas.
- Dataset sintetis harus diberi nama dan metadata yang jelas (`synthetic_*`), dan tidak boleh dicampur dengan data nyata di berkas evaluasi.
- Dokumentasikan di `ml/README.md` (dibuat saat tugas ini dikerjakan): sumber label, definisi anomali, jumlah data per kelas, rentang waktu, perangkat dan pengiriman yang dipakai.

## 3. Fitur

Kandidat (FR-25). Fitur final ditetapkan dari data dan keputusan tim (D-14).

| Fitur | Definisi | Catatan |
|---|---|---|
| `temperature` | Suhu pengukuran saat ini | |
| `prev_temperature` | Suhu pendahulu menurut `measured_at` | Kosong untuk pengukuran pertama |
| `delta` | `temperature - prev_temperature` | |
| `delta_per_minute` | `delta` dibagi selisih menit antar pengukuran | Perlu agar interval tak seragam tidak menyesatkan |
| `trend_n` | Kemiringan suhu pada N pengukuran terakhir | N ditetapkan dari data |
| `gap_minutes` | Selisih menit ke pendahulu | Data setelah offline panjang punya jarak besar |
| `has_prev` | 1 bila ada pendahulu, 0 bila tidak | Mengisi D-07 |
| `commodity_min_c`, `commodity_max_c` | Batas suhu pengiriman | Hanya bila batas sudah disepakati (D-14) |

Aturan:
- Semua fitur dihitung oleh satu fungsi di `app/ml/features.py`. Skrip pelatihan di `ml/` mengimpor fungsi yang sama.
- Pendahulu ditentukan dari `measured_at`, bukan `id` atau `received_at`.
- Hanya pengukuran dari perangkat dan pengiriman yang sama yang menjadi pendahulu.
- Jangan memakai fitur yang bocor dari label (misalnya fitur yang secara langsung adalah ambang yang dipakai membuat label) tanpa menyatakannya.

## 4. Pelatihan dan evaluasi (FR-30)

Skrip di `ml/`, dijalankan manual, tidak di layanan produksi:

- `ml/train.py`: baca dataset, bentuk fitur, pisahkan data, latih `DecisionTreeClassifier`, simpan artefak `ml/models/dt-<versi>.joblib` beserta berkas metadata (versi, tanggal, daftar fitur, parameter, hash dataset).
- `ml/evaluate.py`: hitung metrik pada data uji, tulis laporan.

Pembagian data:
- Pisahkan menurut **pengiriman** atau menurut **waktu**, tidak acak per baris. Pembagian acak per baris membuat pengukuran bertetangga masuk ke latih dan uji sekaligus, dan itu kebocoran data pada deret waktu.
- Bila data hanya satu pengiriman, pisahkan menurut waktu (bagian awal latih, bagian akhir uji) dan nyatakan keterbatasannya.

Metrik wajib: *confusion matrix*, *precision*, *recall*, F1 untuk kelas `Anomali`. Akurasi hanya pelengkap, terutama bila kelas tidak seimbang. Pertimbangkan `class_weight='balanced'` bila anomali jarang.

Hiperparameter (`max_depth`, `min_samples_leaf`) dipilih dengan validasi pada data latih (misalnya validasi silang yang menghormati waktu), bukan dengan melihat data uji berulang kali.

Laporan evaluasi wajib memuat: sumber label, jumlah data per kelas, cara pembagian, metrik, dan keterbatasan (terutama bila label dibuat dari aturan yang sama dengan pembanding). **Jangan mencantumkan angka yang belum pernah dijalankan.** Hasil evaluasi belum ada pada saat dokumen ini ditulis.

## 5. Inferensi di server

`app/ml/model.py`:
- Memuat artefak sekali saat *worker* mulai; lokasi dari variabel lingkungan `MODEL_PATH` (tambahkan ke `.env.example` saat dibuat).
- `predict(features) -> "NORMAL" | "ANOMALI"` dan `version` (dibaca dari metadata artefak).
- Model gagal dimuat: job menjadi `FAILED`, API penerimaan tetap berjalan.

`services/detection.py` mengikuti alur di ARCHITECTURE bagian 7: ambil job, baca pengukuran berurutan, bentuk fitur, prediksi, *upsert*.

## 6. Pemrosesan ulang data terlambat (FR-28, FR-29)

Fitur bergantung pada pendahulu. Bila pengukuran dengan `measured_at` lebih awal tiba setelah yang lebih baru sudah diproses, pendahulu pengukuran berikutnya berubah, dan hasilnya bisa berubah. Karena itu:

- Ingest sudah menarik `analysis_jobs.from_measured_at` mundur ke pengukuran paling awal pada batch.
- Worker memproses ulang dari `from_measured_at` ditambah satu pendahulunya.
- Penyimpanan memakai *upsert* pada `(measurement_id, model_version)`, jadi pemrosesan ulang tidak membuat baris ganda.

Tes wajib: kirim data baru dulu, proses; kirim data lama yang menyela, proses ulang; pastikan jumlah baris hasil sama dengan jumlah pengukuran dan label pengukuran yang terdampak dihitung ulang.

## 7. Tes

- `tests/test_features.py`: fitur dihitung benar untuk deret kecil, pendahulu menurut `measured_at`, pengukuran pertama.
- `tests/test_detection.py`: worker memproses job, hasil tidak ganda saat job diulang, job gagal tidak menghentikan ingest, reprocessing setelah data terlambat. Pakai model kecil yang dilatih di dalam tes dari data tulisan tangan; jangan memakai artefak nyata di tes.
- Tes tidak boleh menegaskan "akurasi minimal" model nyata.
