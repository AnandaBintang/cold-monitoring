"""Muat model Decision Tree terlatih dan prediksi. Dipakai worker, tanpa akses database.

Artefak: `<nama>.joblib` dengan berkas metadata `<nama>.json` di sebelahnya. `joblib` memakai
pickle, jadi hanya muat artefak dari lokasi tepercaya yang dikendalikan operator (`MODEL_PATH`).
"""
import json
from pathlib import Path

import joblib

from app.ml.features import FEATURE_NAMES

LABELS = ("NORMAL", "ANOMALI")


class ModelError(Exception):
    """Model tidak bisa dimuat atau tidak cocok dengan definisi fitur saat ini."""


class DetectionModel:
    def __init__(self, classifier, version: str):
        self._clf = classifier
        self.version = version

    @classmethod
    def load(cls, path: str | Path) -> "DetectionModel":
        path = Path(path)
        meta_path = path.with_suffix(".json")
        try:
            meta = json.loads(meta_path.read_text())
            clf = joblib.load(path)
        except Exception as exc:  # berkas hilang, rusak, atau metadata tidak terbaca
            raise ModelError("Model tidak dapat dimuat: %s" % type(exc).__name__) from exc
        if meta.get("features") != FEATURE_NAMES:
            raise ModelError("Daftar fitur model tidak sama dengan app/ml/features.py.")
        if not meta.get("version"):
            raise ModelError("Metadata model tidak memuat versi.")
        if set(getattr(clf, "classes_", [])) - set(LABELS):
            raise ModelError("Kelas model di luar NORMAL dan ANOMALI.")
        return cls(clf, str(meta["version"]))

    def predict(self, rows: list[list[float]]) -> list[str]:
        if not rows:
            return []
        return [str(label) for label in self._clf.predict(rows)]
