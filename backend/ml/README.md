# ml/: pelatihan dan evaluasi Decision Tree

Skrip offline untuk modul M5. Tidak dijalankan oleh layanan produksi. Spesifikasi lengkap ada di `docs/ML_SPEC.md`.

## Status keputusan (T-30)

Tim ML dan tim Teknik Logistik belum memberi label nyata. Sampai itu terjadi, pipeline dibangun dan diuji end to end dengan **data sintetis**, dan keputusan di bawah memakai rekomendasi pengembang. Semuanya tercatat di `docs/DECISIONS.md` (A-11 sampai A-13) dan harus dikonfirmasi tim.

### Sumber label (D-20): sementara hanya sintetis

- Dataset sintetis dibangkitkan oleh `ml/synthetic.py`. Nama berkas selalu berawalan `synthetic_`.
- Label `Anomali` diberikan pada pengukuran di dalam *episode* kejadian yang disisipkan generator (pintu terbuka, pendingin mati: suhu naik bertahap lalu turun), bukan dari ambang suhu. Dengan begitu label tidak sama dengan satu fitur.
- Karena dibuat oleh kita sendiri, bentuk anomali sintetis mencerminkan asumsi kita, bukan fisika sebenarnya. **Metrik dari dataset ini hanya membuktikan pipeline berjalan. Jangan dikutip sebagai kinerja model.** Laporan evaluasi otomatis diberi label "sintetis, hanya uji pipeline".
- Label nyata (ahli Teknik Logistik atau catatan kejadian eksperimen) tetap dibutuhkan sebelum model dipakai sungguhan. Metode pelabelan sudah diputuskan (A-26: aturan suhu dari Teknik Logistik), tetapi angka batasnya (D-14) belum ada.

### Fitur awal (D-14)

Didefinisikan sekali di `app/ml/features.py` (`FEATURE_NAMES`), dipakai pelatihan dan inferensi:

| Fitur | Definisi |
|---|---|
| `temperature` | Suhu pengukuran ini (derajat C) |
| `delta` | `temperature` dikurangi suhu pendahulu |
| `delta_per_minute` | `delta` dibagi selisih menit ke pendahulu |
| `gap_minutes` | Selisih menit ke pendahulu |
| `has_prev` | 1 bila ada pendahulu, 0 bila tidak |
| `trend_3` | Kemiringan suhu (derajat C per menit) pada sampai 3 pengukuran terakhir termasuk yang ini |

Batas suhu komoditas (`commodity_min_c`, `commodity_max_c`) **tidak** dipakai: batasnya belum disepakati dan akan bocor ke label bila label berasal dari batas itu. Pendahulu ditentukan dari `measured_at` pada perangkat dan pengiriman yang sama.

### Pengukuran pertama (D-07)

Tanpa pendahulu, `delta`, `delta_per_minute`, `gap_minutes`, dan `trend_3` bernilai 0 dan `has_prev` bernilai 0. Pohon dapat memisahkan kasus ini lewat `has_prev`.

## Format dataset

CSV dengan kolom: `device_id, shipment_id, measured_at, temperature, label`. `measured_at` ISO 8601 dengan zona waktu; `label` bernilai `NORMAL` atau `ANOMALI`. Berkas CSV tidak masuk Git (`.gitignore`).

## Menjalankan

```bash
python -m ml.synthetic --out ml/datasets/synthetic_v1.csv --shipments 6 --seed 42
python -m ml.train --dataset ml/datasets/synthetic_v1.csv --version synthetic-v1
python -m ml.evaluate --dataset ml/datasets/synthetic_v1.csv --model ml/models/dt-synthetic-v1.joblib --out ml/reports/synthetic-v1.md
```

`ml/models/*.json` dan `ml/reports/` tidak masuk Git. Pembagian data per pengiriman (pengiriman utuh masuk latih atau uji, bukan baris acak). Bila hanya ada satu pengiriman, pembagian menurut waktu. Server memuat model dari `MODEL_PATH`.
