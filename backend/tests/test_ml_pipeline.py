import json
import sys

import pytest

from app.ml.model import DetectionModel
from ml import evaluate, synthetic, train
from ml.data import load_dataset, split_indices


def run(monkeypatch, module, *argv):
    monkeypatch.setattr(sys, "argv", [module.__name__, *argv])
    module.main()


@pytest.fixture
def pipeline(tmp_path, monkeypatch):
    ds = tmp_path / "synthetic_t.csv"
    run(monkeypatch, synthetic, "--out", str(ds), "--shipments", "5", "--readings", "600", "--seed", "1")
    run(monkeypatch, train, "--dataset", str(ds), "--version", "t1", "--out-dir", str(tmp_path / "m"))
    return ds, tmp_path / "m" / "dt-t1.joblib"


def test_end_to_end_artifact_loads_in_server_code(pipeline):
    ds, model = pipeline
    meta = json.loads(model.with_suffix(".json").read_text())
    assert meta["synthetic"] and meta["label_source"] == "sintetis, hanya uji pipeline"
    assert meta["split"]["method"] == "per_shipment" and len(meta["dataset_sha256"]) == 64
    loaded = DetectionModel.load(model)           # artefak yang sama dipakai worker
    assert loaded.version == "t1"
    assert loaded.predict([[3.0, 0, 0, 5, 1, 0]])[0] in ("NORMAL", "ANOMALI")


def test_split_is_by_shipment_without_overlap(pipeline):
    ds, model = pipeline
    meta = json.loads(model.with_suffix(".json").read_text())
    split = meta["split"]
    assert set(split["train_shipments"]).isdisjoint(split["test_shipments"])
    assert split["test_shipments"]


def test_report_is_labeled_synthetic(pipeline, tmp_path, monkeypatch):
    ds, model = pipeline
    out = tmp_path / "r" / "r.md"
    run(monkeypatch, evaluate, "--dataset", str(ds), "--model", str(model), "--out", str(out))
    text = out.read_text()
    assert "Sintetis, hanya uji pipeline" in text
    for needle in ("Confusion matrix".lower(), "precision", "recall", "F1", "Sumber label"):
        assert needle.lower() in text.lower()


def test_evaluate_rejects_changed_dataset(pipeline, tmp_path, monkeypatch):
    ds, model = pipeline
    ds.write_text(ds.read_text() + "\n")
    with pytest.raises(SystemExit):
        run(monkeypatch, evaluate, "--dataset", str(ds), "--model", str(model),
            "--out", str(tmp_path / "x.md"))


def test_single_shipment_splits_by_time(tmp_path, monkeypatch):
    ds = tmp_path / "synthetic_one.csv"
    run(monkeypatch, synthetic, "--out", str(ds), "--shipments", "1", "--readings", "800", "--seed", "3")
    data = load_dataset(ds)
    tr, te, info = split_indices(data)
    assert info["method"] == "by_time"
    assert max(data.times[i] for i in tr) < min(data.times[i] for i in te)


def test_non_synthetic_requires_label_source(tmp_path, monkeypatch):
    synth = tmp_path / "synthetic_a.csv"
    run(monkeypatch, synthetic, "--out", str(synth), "--shipments", "3", "--readings", "300")
    real = tmp_path / "ukur_nyata.csv"
    real.write_text(synth.read_text())
    with pytest.raises(SystemExit):
        run(monkeypatch, train, "--dataset", str(real), "--version", "x", "--out-dir", str(tmp_path / "m"))


def test_synthetic_generator_refuses_non_synthetic_name(tmp_path, monkeypatch):
    with pytest.raises(SystemExit):
        run(monkeypatch, synthetic, "--out", str(tmp_path / "data.csv"))
