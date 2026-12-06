import json
from datetime import datetime, timedelta, timezone

import joblib
import pytest
from sklearn.tree import DecisionTreeClassifier
from sqlalchemy import func, select, update

from app import config
from app.db import SessionLocal
from app.ml.features import FEATURE_NAMES
from app.ml.model import DetectionModel, ModelError
from app.models import AnalysisJob, DetectionResult, Measurement
from app.services import detection
from tests.conftest import DEVICE, SHIPMENT, item

# Data tulisan tangan: lonjakan suhu (delta >= 3 dari pendahulu) adalah Anomali.
# Jarak waktu dan suhu dibuat bervariasi supaya hanya `delta` yang memisahkan kelas.
_X, _Y = [], []
for gap in (5, 10, 20):
    for d, lab in ((0, "NORMAL"), (0.5, "NORMAL"), (-1, "NORMAL"), (2, "NORMAL"),
                   (3, "ANOMALI"), (5, "ANOMALI"), (9, "ANOMALI")):
        _X.append([3.0, d, d / gap, gap, 1, d / gap])
        _Y.append(lab)
_X.append([3.0, 0, 0, 0, 0, 0])
_Y.append("NORMAL")


def make_model(tmp_path, version="test-v1", name="m"):
    clf = DecisionTreeClassifier(random_state=0).fit(_X, _Y)
    path = tmp_path / (name + ".joblib")
    joblib.dump(clf, path)
    path.with_suffix(".json").write_text(json.dumps({"version": version, "features": FEATURE_NAMES}))
    return path


@pytest.fixture
def model(tmp_path):
    return DetectionModel.load(make_model(tmp_path))


def run_all(model):
    with SessionLocal() as s:
        return detection.drain(s, lambda: model)


def results():
    with SessionLocal() as s:
        rows = s.execute(select(Measurement.event_id, DetectionResult.label, DetectionResult.analyzed_at,
                                DetectionResult.model_version)
                         .join(DetectionResult, DetectionResult.measurement_id == Measurement.id)
                         .order_by(Measurement.measured_at)).all()
    return rows


def job_statuses():
    with SessionLocal() as s:
        return [j.status for j in s.scalars(select(AnalysisJob).order_by(AnalysisJob.id))]


def test_worker_labels_normal_and_anomaly(post, model):
    post([item(1, 100, 3.0), item(2, 95, 3.2), item(3, 90, 9.0)])
    assert run_all(model) == 1
    assert [(r.event_id, r.label) for r in results()] == [
        ("EVT-0001", "NORMAL"), ("EVT-0002", "NORMAL"), ("EVT-0003", "ANOMALI")]
    assert {r.model_version for r in results()} == {"test-v1"}
    assert job_statuses() == ["DONE"]


def test_running_job_twice_does_not_duplicate(post, model):
    post([item(1, 100, 3.0), item(2, 95, 9.0)])
    run_all(model)
    with SessionLocal() as s:
        s.execute(update(AnalysisJob).values(status="PENDING", started_at=None, finished_at=None))
        s.commit()
    run_all(model)
    with SessionLocal() as s:
        assert s.scalar(select(func.count()).select_from(DetectionResult)) == 2


def test_new_model_version_keeps_old_results(post, tmp_path, model):
    post([item(1, 100, 3.0)])
    run_all(model)
    post([item(2, 90, 3.0)])
    run_all(DetectionModel.load(make_model(tmp_path, version="test-v2", name="m2")))
    with SessionLocal() as s:
        versions = s.execute(select(DetectionResult.model_version, func.count())
                             .group_by(DetectionResult.model_version)).all()
    assert dict(versions) == {"test-v1": 1, "test-v2": 1}  # D-05: versi lama tetap tersimpan


def test_model_load_failure_fails_job_but_ingest_keeps_working(post, tmp_path):
    def broken():
        return DetectionModel.load(tmp_path / "tidak-ada.joblib")

    assert post([item(1)]).status_code == 200
    with SessionLocal() as s:
        assert detection.drain(s, broken) == 1
    with SessionLocal() as s:
        job = s.scalars(select(AnalysisJob)).one()
        assert job.status == "FAILED" and "ModelError" in job.error_message
    assert post([item(2)]).status_code == 200            # penerimaan data tidak terganggu
    with SessionLocal() as s:
        assert s.scalar(select(func.count()).select_from(DetectionResult)) == 0
        assert s.scalar(select(func.count()).select_from(Measurement)) == 2


def test_model_with_wrong_features_is_rejected(tmp_path):
    path = make_model(tmp_path)
    path.with_suffix(".json").write_text(json.dumps({"version": "x", "features": ["temperature"]}))
    with pytest.raises(ModelError):
        DetectionModel.load(path)


def test_stale_running_job_returns_to_pending(post):
    post([item(1)])
    old = datetime.now(timezone.utc) - timedelta(seconds=config.JOB_TIMEOUT_SECONDS + 60)
    with SessionLocal() as s:
        s.execute(update(AnalysisJob).values(status="RUNNING", started_at=old))
        s.commit()
    with SessionLocal() as s:
        assert detection.recover_stale_jobs(s) == 1
    assert job_statuses() == ["PENDING"]


def test_fresh_running_job_is_left_alone(post):
    post([item(1)])
    with SessionLocal() as s:
        s.execute(update(AnalysisJob).values(status="RUNNING", started_at=datetime.now(timezone.utc)))
        s.commit()
    with SessionLocal() as s:
        assert detection.recover_stale_jobs(s) == 0
    assert job_statuses() == ["RUNNING"]


def test_stale_job_merges_into_existing_pending_job(post):
    post([item(1, 100)])
    old = datetime.now(timezone.utc) - timedelta(seconds=config.JOB_TIMEOUT_SECONDS + 60)
    with SessionLocal() as s:
        s.execute(update(AnalysisJob).values(status="RUNNING", started_at=old))
        s.commit()
    post([item(2, 30)])                                   # job PENDING baru untuk pasangan yang sama
    with SessionLocal() as s:
        assert detection.recover_stale_jobs(s) == 1
    assert sorted(job_statuses()) == ["FAILED", "PENDING"]
    with SessionLocal() as s:
        pending = s.scalar(select(AnalysisJob).where(AnalysisJob.status == "PENDING"))
        stale = s.scalar(select(AnalysisJob).where(AnalysisJob.status == "FAILED"))
        assert pending.from_measured_at <= stale.from_measured_at


def test_default_poll_interval_meets_nfr_04():
    assert config.WORKER_POLL_SECONDS < 60


def test_no_pending_job_is_a_noop(model):
    assert run_all(model) == 0


def test_worker_cli_once_processes_jobs(post, tmp_path, monkeypatch):
    path = make_model(tmp_path)
    post([item(1, 100, 3.0), item(2, 95, 9.0)])
    monkeypatch.setattr(config, "MODEL_PATH", str(path))
    monkeypatch.setattr("sys.argv", ["worker", "--once"])
    from app import worker
    worker.main()
    assert [r.label for r in results()] == ["NORMAL", "ANOMALI"]


def test_latest_results_picks_newest_version_and_exposes_metadata(post, tmp_path, model):
    from app.schemas.detection import DetectionOut
    post([item(1, 100, 3.0), item(2, 90, 3.0)])
    run_all(model)
    post([item(3, 80, 3.0)])
    run_all(DetectionModel.load(make_model(tmp_path, version="test-v2", name="m2")))
    sub = detection.latest_results().subquery()
    with SessionLocal() as s:
        rows = s.execute(
            select(Measurement.event_id, sub.c.label, sub.c.model_version, sub.c.analyzed_at)
            .outerjoin(sub, sub.c.measurement_id == Measurement.id)
            .order_by(Measurement.measured_at)).all()
    # EVT-1 dan EVT-2 hanya punya hasil v1; EVT-3 hanya v2 (job kedua dimulai dari data baru).
    assert [(r.event_id, r.model_version) for r in rows] == [
        ("EVT-0001", "test-v1"), ("EVT-0002", "test-v1"), ("EVT-0003", "test-v2")]
    out = DetectionOut(**detection.detection_payload(rows[0].label, rows[0].model_version, rows[0].analyzed_at))
    assert out.label == "Normal" and out.model_version == "test-v1" and out.analyzed_at is not None
    # belum dianalisis: semua null
    assert DetectionOut(**detection.detection_payload(None, None, None)).model_dump() == {
        "label": None, "model_version": None, "analyzed_at": None}


def test_latest_results_prefers_newer_analysis_of_same_measurement(post, tmp_path, model):
    post([item(1, 100, 3.0)])
    run_all(model)
    with SessionLocal() as s:                              # simulasikan reprocessing oleh model v2
        s.execute(update(AnalysisJob).values(status="PENDING", started_at=None))
        s.commit()
    run_all(DetectionModel.load(make_model(tmp_path, version="test-v2", name="m2")))
    sub = detection.latest_results().subquery()
    with SessionLocal() as s:
        assert s.scalar(select(func.count()).select_from(DetectionResult)) == 2
        rows = s.execute(select(sub.c.model_version)).all()
    assert [r.model_version for r in rows] == ["test-v2"]
