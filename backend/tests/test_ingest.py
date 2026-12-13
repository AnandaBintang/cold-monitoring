from datetime import datetime, timedelta, timezone
from concurrent.futures import ThreadPoolExecutor

from sqlalchemy import func, select

from app.db import SessionLocal
from app.models import AnalysisJob, AuditLog, Measurement, SyncLog
from tests.conftest import ATTACHED, DEVICE, KEY, SHIPMENT, item


def q(stmt):
    with SessionLocal() as s:
        return s.execute(stmt).all()


def count(model):
    with SessionLocal() as s:
        return s.scalar(select(func.count()).select_from(model))


def test_single_valid_measurement(post):
    r = post([item(1)])
    assert r.status_code == 200
    assert r.json() == {"accepted": ["EVT-0001"], "duplicates": [], "rejected": []}
    row = q(select(Measurement))[0][0]
    assert row.measured_at < row.received_at
    assert row.time_flag == "NORMAL"
    assert count(SyncLog) == 1 and count(AnalysisJob) == 1


def test_late_batch_keeps_original_measured_at(post):
    old = datetime.now(timezone.utc) - timedelta(hours=30)
    m = {"event_id": "EVT-9", "measured_at": old.isoformat(), "temperature": 4.0}
    assert post([m]).status_code == 200
    row = q(select(Measurement))[0][0]
    assert abs((row.measured_at - old).total_seconds()) < 1
    assert (row.received_at - row.measured_at) > timedelta(hours=29)


def test_resend_same_batch_is_idempotent(post):
    batch = [item(i) for i in range(5)]
    assert post(batch).json()["accepted"] == ["EVT-000%d" % i for i in range(5)]
    r = post(batch).json()
    assert r["accepted"] == [] and len(r["duplicates"]) == 5
    assert count(Measurement) == 5
    assert count(SyncLog) == 2


def test_partial_batch_rejects_only_bad_items(post):
    bad_ts = {"event_id": "EVT-B", "measured_at": "2026-10-20T10:00:00", "temperature": 3.0}
    r = post([
        item(1),
        item(2, temp="dingin"),
        bad_ts,
        {"measured_at": datetime.now(timezone.utc).isoformat(), "temperature": 3.0},
        item(5, humidity=140),
        item(6),
    ]).json()
    assert r["accepted"] == ["EVT-0001", "EVT-0006"]
    reasons = {x["index"]: x["reason"] for x in r["rejected"]}
    assert reasons == {1: "temperature_not_numeric", 2: "measured_at_no_timezone",
                       3: "event_id_missing", 4: "humidity_out_of_range"}
    assert count(Measurement) == 2
    with SessionLocal() as s:
        log = s.scalar(select(SyncLog))
        assert (log.items_total, log.items_accepted, log.items_rejected) == (6, 2, 4)


def test_random_order_batch_sets_job_from_earliest(post):
    batch = [item(1, 10), item(2, 300), item(3, 45), item(4, 120)]
    post(batch)
    with SessionLocal() as s:
        job = s.scalar(select(AnalysisJob))
        earliest = s.scalar(select(func.min(Measurement.measured_at)))
        assert job.from_measured_at == earliest and job.status == "PENDING"


def test_late_data_merges_into_single_pending_job(post):
    post([item(1, 10)])
    post([item(2, 500)])
    post([item(3, 5)])
    with SessionLocal() as s:
        jobs = s.scalars(select(AnalysisJob)).all()
        assert len(jobs) == 1
        assert jobs[0].from_measured_at == s.scalar(select(func.min(Measurement.measured_at)))


def test_duplicate_only_batch_creates_no_new_job(post):
    post([item(1)])
    with SessionLocal() as s:
        s.query(AnalysisJob).update({"status": "DONE"})
        s.commit()
    post([item(1)])
    assert count(AnalysisJob) == 1


def test_wrong_or_missing_credential_is_401_and_stores_nothing(post):
    assert post([item(1)], key="salah").status_code == 401
    assert post([item(1)], key=None).status_code == 401
    assert post([item(1)], device="TIDAK-ADA").status_code == 401
    assert count(Measurement) == 0
    actions = [r[0].action for r in q(select(AuditLog))]
    assert actions.count("device_auth_failed") == 3


def test_device_not_attached_to_shipment_is_403(post):
    assert post([item(1)], shipment="SHP-LAIN").status_code == 403
    assert count(Measurement) == 0


def test_measured_at_outside_attachment_is_rejected(post):
    before = (ATTACHED - timedelta(hours=1)).isoformat()
    r = post([{"event_id": "E1", "measured_at": before, "temperature": 3.0}, item(2)]).json()
    assert r["accepted"] == ["EVT-0002"]
    assert r["rejected"][0]["reason"] == "measured_at_outside_attachment"


def test_late_data_for_closed_shipment_within_attachment_is_accepted(post):
    from app.models import ShipmentDevice
    with SessionLocal() as s:
        link = s.get(ShipmentDevice, (SHIPMENT, DEVICE))
        link.detached_at = datetime.now(timezone.utc) - timedelta(hours=1)
        s.commit()
    inside = (datetime.now(timezone.utc) - timedelta(hours=3)).isoformat()
    after = datetime.now(timezone.utc).isoformat()
    r = post([{"event_id": "IN", "measured_at": inside, "temperature": 3.0},
              {"event_id": "OUT", "measured_at": after, "temperature": 3.0}]).json()
    assert r["accepted"] == ["IN"]
    assert r["rejected"][0]["reason"] == "measured_at_outside_attachment"


def test_batch_over_limit_is_413(post):
    assert post([item(i) for i in range(101)]).status_code == 413
    assert count(Measurement) == 0
    assert post([item(i) for i in range(100)]).status_code == 200


def test_empty_or_malformed_payload_is_422(post, client):
    assert post([]).status_code == 422
    r = client.post("/api/v1/measurements", headers={"X-Device-Key": KEY}, json={"device_id": DEVICE})
    assert r.status_code == 422


def test_same_event_id_with_different_content_keeps_first_and_logs_conflict(post):
    post([item(1, temp=3.2)])
    r = post([item(1, temp=9.9)]).json()
    assert r["duplicates"] == ["EVT-0001"]
    assert q(select(Measurement.temperature_c))[0][0] == __import__("decimal").Decimal("3.20")
    assert "event_id_conflict" in [r[0].action for r in q(select(AuditLog))]


def test_future_measured_at_is_flagged_ahead(post):
    future = (datetime.now(timezone.utc) + timedelta(hours=2)).isoformat()
    post([{"event_id": "F1", "measured_at": future, "temperature": 3.0}])
    assert q(select(Measurement.time_flag))[0][0] == "AHEAD"


def test_concurrent_retries_do_not_duplicate(post):
    batch = [item(i) for i in range(20)]
    with ThreadPoolExecutor(max_workers=4) as pool:
        responses = list(pool.map(lambda _: post(batch), range(4)))
    assert all(r.status_code == 200 for r in responses)
    assert count(Measurement) == 20
    assert sum(len(r.json()["accepted"]) for r in responses) == 20


def test_failed_transaction_returns_503_and_stores_nothing(post, monkeypatch):
    from app.services import ingestion

    def boom(*a, **k):
        raise RuntimeError("simulasi gagal")
    monkeypatch.setattr(ingestion, "_enqueue_job", boom)
    r = post([item(1), item(2)])
    assert r.status_code == 503
    assert "accepted" not in r.json()
    assert count(Measurement) == 0 and count(SyncLog) == 0
    monkeypatch.undo()
    assert post([item(1), item(2)]).json()["accepted"] == ["EVT-0001", "EVT-0002"]


def test_many_consecutive_batches_on_pooled_connections_never_fail(post):
    """Regresi: setelah beberapa eksekusi, psycopg menyiapkan statement di server dan memakai rencana
    generik. Predikat indeks parsial yang dikirim sebagai parameter terikat tidak lagi cocok, dan upsert
    job gagal dengan 503 pada sebagian permintaan. Ditemukan lewat uji beban (T-70)."""
    for n in range(1, 21):
        r = post([item(n, 120 - n)])
        assert r.status_code == 200, "permintaan ke-%d gagal: %s" % (n, r.text)
    assert count(Measurement) == 20 and count(AnalysisJob) == 1
