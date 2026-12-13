"""M5: pemrosesan job deteksi anomali (FR-23, FR-24, FR-27 sampai FR-29).

Alur: klaim job PENDING, baca pengukuran sejak `from_measured_at` (ditambah konteks
pendahulu), bentuk fitur, prediksi, upsert `detection_results`, tandai DONE. Gagal
berarti FAILED; penerimaan data tidak terpengaruh (NFR-16).
"""
import logging
from datetime import datetime, timedelta, timezone
from typing import Callable

from sqlalchemy import Select, func, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import config
from app.ml.features import CONTEXT_POINTS, Point, build_features
from app.ml.model import DetectionModel
from app.models import AnalysisJob, DetectionResult, Measurement

log = logging.getLogger("coldchain.detection")
_CHUNK = 1000


def recover_stale_jobs(session: Session, timeout_seconds: int | None = None) -> int:
    """Kembalikan job RUNNING yang macet ke PENDING. Mengembalikan jumlah job yang ditangani."""
    limit = datetime.now(timezone.utc) - timedelta(
        seconds=config.JOB_TIMEOUT_SECONDS if timeout_seconds is None else timeout_seconds)
    stale = list(session.scalars(
        select(AnalysisJob).where(AnalysisJob.status == "RUNNING", AnalysisJob.started_at < limit)
        .with_for_update(skip_locked=True)))
    try:
        for job in stale:
            pending = session.scalar(
                select(AnalysisJob).where(
                    AnalysisJob.device_id == job.device_id, AnalysisJob.shipment_id == job.shipment_id,
                    AnalysisJob.status == "PENDING").with_for_update())
            if pending is not None:
                # Sudah ada job PENDING untuk pasangan yang sama (indeks unik parsial):
                # gabungkan titik awalnya, lalu tutup job macet.
                pending.from_measured_at = min(pending.from_measured_at, job.from_measured_at)
                job.status = "FAILED"
                job.finished_at = datetime.now(timezone.utc)
                job.error_message = "Job macet digabung ke job PENDING lain."
            else:
                job.status = "PENDING"
                job.started_at = None
        session.commit()
    except IntegrityError:
        # Ingest membuat job PENDING di sela pemeriksaan; coba lagi pada putaran berikutnya.
        session.rollback()
        return 0
    return len(stale)


def claim_next_job(session: Session) -> AnalysisJob | None:
    job = session.scalar(
        select(AnalysisJob).where(AnalysisJob.status == "PENDING")
        .order_by(AnalysisJob.created_at, AnalysisJob.id).limit(1).with_for_update(skip_locked=True))
    if job is None:
        session.rollback()
        return None
    job.status = "RUNNING"
    job.started_at = datetime.now(timezone.utc)
    session.commit()  # lepas kunci; data baru boleh membuat job PENDING baru selama job ini jalan
    return job


def _load_points(session: Session, job: AnalysisJob) -> tuple[list[Point], datetime]:
    base = select(Measurement.id, Measurement.measured_at, Measurement.temperature_c).where(
        Measurement.device_id == job.device_id, Measurement.shipment_id == job.shipment_id)
    rows = list(session.execute(
        base.where(Measurement.measured_at >= job.from_measured_at)
        .order_by(Measurement.measured_at, Measurement.id)))
    context = list(session.execute(
        base.where(Measurement.measured_at < job.from_measured_at)
        .order_by(Measurement.measured_at.desc(), Measurement.id.desc()).limit(CONTEXT_POINTS)))
    pts = [Point(r.id, job.device_id, job.shipment_id, r.measured_at, float(r.temperature_c))
           for r in rows + context]
    return pts, job.from_measured_at


def _run(session: Session, job: AnalysisJob, model: DetectionModel) -> int:
    points, start = _load_points(session, job)
    targets = [p for p in points if p.measured_at >= start]
    features = build_features(points)
    ordered = sorted(targets, key=lambda p: (p.measured_at, p.id))
    labels = model.predict([features[p.id] for p in ordered])
    now = datetime.now(timezone.utc)
    values = [{"measurement_id": p.id, "label": label, "model_version": model.version,
               "analyzed_at": now} for p, label in zip(ordered, labels)]
    for i in range(0, len(values), _CHUNK):
        stmt = pg_insert(DetectionResult).values(values[i:i + _CHUNK])
        stmt = stmt.on_conflict_do_update(
            constraint="uq_detection_measurement_model",
            set_={"label": stmt.excluded.label, "analyzed_at": stmt.excluded.analyzed_at})
        session.execute(stmt)
    session.execute(
        update(AnalysisJob).where(AnalysisJob.id == job.id, AnalysisJob.status == "RUNNING")
        .values(status="DONE", finished_at=now, error_message=None))
    session.commit()
    return len(values)


def _fail(session: Session, job_id: int, exc: Exception) -> None:
    session.rollback()
    message = ("%s: %s" % (type(exc).__name__, exc))[:500]
    session.execute(
        update(AnalysisJob).where(AnalysisJob.id == job_id)
        .values(status="FAILED", finished_at=datetime.now(timezone.utc), error_message=message))
    session.commit()


def process_next(session: Session, get_model: Callable[[], DetectionModel]) -> bool:
    """Proses satu job PENDING. False bila tidak ada job."""
    job = claim_next_job(session)
    if job is None:
        return False
    job_id = job.id
    try:
        count = _run(session, job, get_model())
        log.info("job %s selesai: %d hasil", job_id, count)
    except Exception as exc:
        log.exception("job %s gagal", job_id)
        _fail(session, job_id, exc)
    return True


def drain(session: Session, get_model: Callable[[], DetectionModel]) -> int:
    """Proses semua job PENDING yang ada. Mengembalikan jumlah job yang diproses."""
    recover_stale_jobs(session)
    n = 0
    while process_next(session, get_model):
        n += 1
    return n


API_LABELS = {"NORMAL": "Normal", "ANOMALI": "Anomali"}


def latest_results(measurement_ids=None) -> Select:
    """Subquery: hasil terbaru (menurut `analyzed_at`) per pengukuran, dengan `model_version`.

    `measurement_ids` (daftar atau subquery) membatasi pekerjaan ke pengukuran yang dibutuhkan. Dipakai endpoint riwayat dan anomali (NFR-21). Hasil versi model lama tetap tersimpan
    (D-05), tetapi tampilan memakai yang terbaru. Join dengan `measurement_id`.
    """
    inner = select(
        DetectionResult.measurement_id, DetectionResult.label,
        DetectionResult.model_version, DetectionResult.analyzed_at,
        func.row_number().over(
            partition_by=DetectionResult.measurement_id,
            order_by=(DetectionResult.analyzed_at.desc(), DetectionResult.id.desc())).label("rn"),
    )
    if measurement_ids is not None:
        # Filter pada kolom partisi didorong ke dalam window oleh planner PostgreSQL.
        inner = inner.where(DetectionResult.measurement_id.in_(measurement_ids))
    ranked = inner.subquery()
    return select(ranked.c.measurement_id, ranked.c.label, ranked.c.model_version,
                  ranked.c.analyzed_at).where(ranked.c.rn == 1)


def detection_payload(label: str | None, model_version: str | None,
                      analyzed_at: datetime | None) -> dict:
    """Ubah baris hasil menjadi dict untuk `DetectionOut`; label DB `NORMAL` menjadi `Normal`."""
    if label is None:
        return {"label": None, "model_version": None, "analyzed_at": None}
    return {"label": API_LABELS[label], "model_version": model_version, "analyzed_at": analyzed_at}
