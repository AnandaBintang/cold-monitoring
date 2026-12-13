"""Baca dataset CSV dan bentuk fitur dengan fungsi yang sama dengan inferensi."""
import csv
import hashlib
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from app.ml.features import Point, build_features

COLUMNS = ["device_id", "shipment_id", "measured_at", "temperature", "label"]
LABELS = ("NORMAL", "ANOMALI")


@dataclass
class Dataset:
    shipments: list[str]          # pengiriman per baris, sejajar dengan X dan y
    times: list[datetime]
    X: list[list[float]]
    y: list[str]


def file_sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_dataset(path: str | Path) -> Dataset:
    points, labels, ships, times = [], [], [], []
    with open(path, newline="") as fh:
        reader = csv.DictReader(fh)
        missing = set(COLUMNS) - set(reader.fieldnames or [])
        if missing:
            raise SystemExit("Kolom dataset kurang: %s" % ", ".join(sorted(missing)))
        for i, row in enumerate(reader, start=1):
            ts = datetime.fromisoformat(row["measured_at"])
            if ts.tzinfo is None:
                raise SystemExit("Baris %d: measured_at tanpa zona waktu." % (i + 1))
            if row["label"] not in LABELS:
                raise SystemExit("Baris %d: label harus NORMAL atau ANOMALI." % (i + 1))
            points.append(Point(i, row["device_id"], row["shipment_id"], ts, float(row["temperature"])))
            labels.append(row["label"])
            ships.append(row["shipment_id"])
            times.append(ts)
    feats = build_features(points)
    return Dataset(ships, times, [feats[p.id] for p in points], labels)


def split_indices(ds: Dataset, test_fraction: float = 0.3, seed: int = 42):
    """Kembalikan (indeks latih, indeks uji, info pembagian).

    Dua pengiriman atau lebih: pengiriman utuh masuk latih atau uji. Satu pengiriman:
    bagian awal untuk latih, bagian akhir untuk uji. Tidak ada pembagian acak per baris.
    """
    import random
    ships = sorted(set(ds.shipments))
    if len(ships) >= 2:
        order = ships[:]
        random.Random(seed).shuffle(order)
        n_test = max(1, round(len(order) * test_fraction))
        test_ships = sorted(order[:n_test])
        tr = [i for i, s in enumerate(ds.shipments) if s not in test_ships]
        te = [i for i, s in enumerate(ds.shipments) if s in test_ships]
        return tr, te, {"method": "per_shipment", "test_shipments": test_ships,
                        "train_shipments": sorted(set(ships) - set(test_ships))}
    ordered = sorted(range(len(ds.times)), key=lambda i: ds.times[i])
    cut = int(len(ordered) * (1 - test_fraction))
    cutoff = ds.times[ordered[cut]]
    tr = [i for i in ordered if ds.times[i] < cutoff]
    te = [i for i in ordered if ds.times[i] >= cutoff]
    return tr, te, {"method": "by_time", "cutoff": cutoff.isoformat(),
                    "note": "Satu pengiriman saja; hasil uji kurang dapat digeneralisasi."}


def split_from_info(ds: Dataset, info: dict):
    if info["method"] == "per_shipment":
        test = set(info["test_shipments"])
        return ([i for i, s in enumerate(ds.shipments) if s not in test],
                [i for i, s in enumerate(ds.shipments) if s in test])
    cutoff = datetime.fromisoformat(info["cutoff"])
    return ([i for i, t in enumerate(ds.times) if t < cutoff],
            [i for i, t in enumerate(ds.times) if t >= cutoff])
