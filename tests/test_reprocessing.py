from sqlalchemy import func, select

from app.db import SessionLocal
from app.models import AnalysisJob, DetectionResult, Measurement
from tests.conftest import item
from tests.test_detection import job_statuses, make_model, model, results, run_all  # noqa: F401


def by_event():
    return {r.event_id: r for r in results()}


def test_late_data_reprocesses_affected_measurements(post, model):  # noqa: F811
    # EVT-1 pada menit -120 (3 C), EVT-3 pada menit -100 (8 C): lonjakan 5 C, Anomali.
    post([item(1, 120, 3.0), item(3, 100, 8.0)])
    run_all(model)
    first = by_event()
    assert first["EVT-0003"].label == "ANOMALI"

    # Data lama menyela (menit -110, 7 C): sekarang EVT-2 yang melonjak, EVT-3 hanya naik 1 C.
    post([item(2, 110, 7.0)])
    with SessionLocal() as s:
        job = s.scalars(select(AnalysisJob).where(AnalysisJob.status == "PENDING")).one()
        m2 = s.scalar(select(Measurement.measured_at).where(Measurement.event_id == "EVT-0002"))
        assert job.from_measured_at == m2            # job ditarik mundur ke data terlambat
    run_all(model)

    second = by_event()
    with SessionLocal() as s:
        assert s.scalar(select(func.count()).select_from(DetectionResult)) == \
            s.scalar(select(func.count()).select_from(Measurement)) == 3
    assert second["EVT-0002"].label == "ANOMALI"
    assert second["EVT-0003"].label == "NORMAL"      # label dihitung ulang
    assert second["EVT-0001"].analyzed_at == first["EVT-0001"].analyzed_at   # sebelum titik awal: tidak diproses ulang
    assert second["EVT-0003"].analyzed_at > first["EVT-0003"].analyzed_at
    assert job_statuses() == ["DONE", "DONE"]


def test_late_data_arriving_before_first_run_is_one_job(post, model):  # noqa: F811
    post([item(3, 100, 8.0)])
    post([item(1, 120, 3.0)])
    assert job_statuses() == ["PENDING"]             # digabung, satu job
    run_all(model)
    assert len(results()) == 2 and by_event()["EVT-0003"].label == "ANOMALI"


def test_late_data_before_earliest_measurement(post, model):  # noqa: F811
    post([item(2, 100, 3.0), item(3, 90, 9.0)])
    run_all(model)
    post([item(1, 130, 3.0)])                        # lebih awal dari semuanya
    run_all(model)
    assert [(r.event_id, r.label) for r in results()] == [
        ("EVT-0001", "NORMAL"), ("EVT-0002", "NORMAL"), ("EVT-0003", "ANOMALI")]


def test_resend_of_old_batch_creates_no_job(post, model):  # noqa: F811
    post([item(1, 100, 3.0)])
    run_all(model)
    post([item(1, 100, 3.0)])                        # duplikat murni
    assert job_statuses() == ["DONE"]
