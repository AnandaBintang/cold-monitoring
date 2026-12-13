"""Latih Decision Tree dan simpan artefak `dt-<versi>.joblib` beserta metadata `.json`.

Pemakaian: python -m ml.train --dataset ml/datasets/synthetic_v1.csv --version synthetic-v1
Dijalankan manual, bukan oleh layanan produksi (FR-30).
"""
import argparse
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import joblib
from sklearn.metrics import f1_score
from sklearn.model_selection import GroupKFold, TimeSeriesSplit
from sklearn.tree import DecisionTreeClassifier

from app.ml.features import FEATURE_NAMES
from ml.data import file_sha256, load_dataset, split_indices

GRID = [{"max_depth": d, "min_samples_leaf": m} for d in (3, 5, 8) for m in (1, 5, 20)]


def _cv_folds(ds, train_idx):
    """Lipatan validasi pada data latih yang menghormati pengiriman atau waktu."""
    ships = sorted({ds.shipments[i] for i in train_idx})
    if len(ships) >= 3:
        groups = [ds.shipments[i] for i in train_idx]
        for a, b in GroupKFold(n_splits=min(3, len(ships))).split(train_idx, groups=groups):
            yield [train_idx[i] for i in a], [train_idx[i] for i in b]
    else:
        ordered = sorted(train_idx, key=lambda i: ds.times[i])
        for a, b in TimeSeriesSplit(n_splits=3).split(ordered):
            yield [ordered[i] for i in a], [ordered[i] for i in b]


def choose_params(ds, train_idx, seed):
    best, best_score = GRID[0], -1.0
    for params in GRID:
        scores = []
        for a, b in _cv_folds(ds, train_idx):
            if len({ds.y[i] for i in a}) < 2:
                continue
            clf = DecisionTreeClassifier(class_weight="balanced", random_state=seed, **params)
            clf.fit([ds.X[i] for i in a], [ds.y[i] for i in a])
            pred = clf.predict([ds.X[i] for i in b])
            scores.append(f1_score([ds.y[i] for i in b], pred, pos_label="ANOMALI", zero_division=0))
        score = sum(scores) / len(scores) if scores else 0.0
        if score > best_score:
            best, best_score = params, score
    return best, best_score


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dataset", required=True)
    ap.add_argument("--version", required=True, help="contoh: synthetic-v1, 2026-12-a")
    ap.add_argument("--label-source", default=None,
                    help="wajib untuk dataset non-sintetis: asal label (ahli, catatan kejadian, aturan)")
    ap.add_argument("--out-dir", default="ml/models")
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    synthetic = Path(args.dataset).name.startswith("synthetic_")
    if not synthetic and not args.label_source:
        raise SystemExit("Dataset non-sintetis wajib menyertakan --label-source.")
    label_source = ("sintetis, hanya uji pipeline" if synthetic else args.label_source)

    ds = load_dataset(args.dataset)
    tr, te, split = split_indices(ds, seed=args.seed)
    if len({ds.y[i] for i in tr}) < 2:
        raise SystemExit("Data latih hanya memuat satu kelas; tidak bisa dilatih.")
    params, cv_f1 = choose_params(ds, tr, args.seed)
    clf = DecisionTreeClassifier(class_weight="balanced", random_state=args.seed, **params)
    clf.fit([ds.X[i] for i in tr], [ds.y[i] for i in tr])

    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    model_path = out / ("dt-%s.joblib" % args.version)
    joblib.dump(clf, model_path)
    meta = {
        "version": args.version,
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "features": FEATURE_NAMES,
        "params": {**params, "class_weight": "balanced", "random_state": args.seed},
        "cv_f1_anomali_mean": round(cv_f1, 4),
        "dataset": Path(args.dataset).name,
        "dataset_sha256": file_sha256(args.dataset),
        "label_source": label_source,
        "synthetic": synthetic,
        "split": split,
        "train_rows": len(tr), "test_rows": len(te),
        "train_class_counts": dict(Counter(ds.y[i] for i in tr)),
    }
    model_path.with_suffix(".json").write_text(json.dumps(meta, indent=2, ensure_ascii=False))
    print("Model disimpan: %s (%s)" % (model_path, label_source))


if __name__ == "__main__":
    main()
