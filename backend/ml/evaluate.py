"""Evaluasi model pada data uji yang disimpan di metadata, lalu tulis laporan Markdown.

Pemakaian: python -m ml.evaluate --dataset ... --model ml/models/dt-<versi>.joblib --out ml/reports/<versi>.md
Angka hanya berasal dari eksekusi nyata dengan dataset yang disebut di laporan.
"""
import argparse
import json
from collections import Counter
from pathlib import Path

import joblib
from sklearn.metrics import confusion_matrix, precision_recall_fscore_support

from ml.data import LABELS, file_sha256, load_dataset, split_from_info


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dataset", required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    meta = json.loads(Path(args.model).with_suffix(".json").read_text())
    if file_sha256(args.dataset) != meta["dataset_sha256"]:
        raise SystemExit("Dataset berbeda dari yang dipakai saat pelatihan (hash tidak cocok).")
    ds = load_dataset(args.dataset)
    _, te = split_from_info(ds, meta["split"])
    clf = joblib.load(args.model)
    y_true = [ds.y[i] for i in te]
    y_pred = [str(p) for p in clf.predict([ds.X[i] for i in te])]

    cm = confusion_matrix(y_true, y_pred, labels=list(LABELS))
    p, r, f, _ = precision_recall_fscore_support(
        y_true, y_pred, labels=["ANOMALI"], zero_division=0)
    acc = sum(1 for a, b in zip(y_true, y_pred) if a == b) / len(y_true)
    counts = Counter(y_true)
    banner = ""
    if meta["synthetic"]:
        banner = ("> **Sintetis, hanya uji pipeline.** Dataset dibangkitkan oleh `ml/synthetic.py`. "
                  "Angka di bawah tidak boleh dikutip sebagai kinerja model.\n\n")

    report = f"""# Laporan evaluasi model {meta['version']}

{banner}## Data

- Dataset: `{meta['dataset']}` (SHA-256 `{meta['dataset_sha256'][:16]}...`)
- Sumber label: {meta['label_source']}
- Pembagian: {meta['split']['method']} ({json.dumps({k: v for k, v in meta['split'].items() if k != 'method'}, ensure_ascii=False)})
- Baris latih: {meta['train_rows']}, baris uji: {len(te)}
- Kelas pada data uji: NORMAL {counts.get('NORMAL', 0)}, ANOMALI {counts.get('ANOMALI', 0)}
- Fitur: {', '.join(meta['features'])}
- Parameter: {json.dumps(meta['params'])}

## Hasil pada data uji

*Confusion matrix* (baris = sebenarnya, kolom = prediksi):

| | pred NORMAL | pred ANOMALI |
|---|---|---|
| **NORMAL** | {cm[0][0]} | {cm[0][1]} |
| **ANOMALI** | {cm[1][0]} | {cm[1][1]} |

Kelas `ANOMALI`: precision {p[0]:.3f}, recall {r[0]:.3f}, F1 {f[0]:.3f}. Akurasi (pelengkap): {acc:.3f}.

## Keterbatasan

- Label berasal dari: {meta['label_source']}. Model hanya bisa sebaik label itu.
- Pembagian per pengiriman atau waktu, bukan acak per baris, untuk menghindari kebocoran pada deret waktu.
- Hiperparameter dipilih dengan validasi pada data latih saja; data uji tidak dipakai untuk memilihnya.
- Batas suhu komoditas tidak menjadi fitur (D-14 belum disepakati).
"""
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(report)
    print("Laporan ditulis ke %s" % args.out)


if __name__ == "__main__":
    main()
