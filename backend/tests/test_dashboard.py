from datetime import datetime, timedelta, timezone

from tests.conftest import SHIPMENT, item
from tests.test_auth import bearer, login, make_user
from tests.test_detection import make_model, model, run_all  # noqa: F401

BASE = "/api/v1/shipments/"


def hdr(client, role="OPERATOR"):
    make_user("u-" + role.lower(), role)
    return bearer(login(client, "u-" + role.lower()).json()["access_token"])


def anomalies(client, h, query="", sid=SHIPMENT):
    return client.get(BASE + sid + "/anomalies" + query, headers=h)


def summary(client, h):
    return client.get("/api/v1/dashboard/summary", headers=h)


def test_auth_required(client):
    assert client.get(BASE + SHIPMENT + "/anomalies").status_code == 401
    assert client.get("/api/v1/dashboard/summary").status_code == 401
    assert anomalies(client, hdr(client), sid="SHP-0-0").status_code == 404


def test_anomaly_log_lists_only_anomalies_with_version_and_time(client, post, model):  # noqa: F811
    h = hdr(client, "MANAJER")
    post([item(1, 100, 3.0), item(2, 90, 9.0), item(3, 80, 9.2), item(4, 70, 9.0), item(5, 60, 3.0)])
    run_all(model)
    body = anomalies(client, h).json()
    # EVT-2 melonjak 6 C; EVT-3 hanya 0.2 C; EVT-4 turun; EVT-5 turun
    assert [i["event_id"] for i in body["items"]] == ["EVT-0002"]
    d = body["items"][0]["detection"]
    assert d["label"] == "Anomali" and d["model_version"] == "test-v1" and d["analyzed_at"]


def test_anomaly_log_paginates_and_is_ordered_by_measured_at(client, post, model):  # noqa: F811
    h = hdr(client)
    # tiga lonjakan: selang normal di antaranya
    post([item(1, 200, 3.0), item(2, 190, 9.0), item(3, 180, 3.0), item(4, 170, 9.0),
          item(5, 160, 3.0), item(6, 150, 9.0)])
    run_all(model)
    first = anomalies(client, h, "?limit=2").json()
    assert [i["event_id"] for i in first["items"]] == ["EVT-0002", "EVT-0004"] and first["next_cursor"]
    second = anomalies(client, h, "?limit=2&cursor=" + first["next_cursor"]).json()
    assert [i["event_id"] for i in second["items"]] == ["EVT-0006"] and second["next_cursor"] is None


def test_unanalyzed_measurements_are_not_in_anomaly_log(client, post):
    post([item(1, 100, 3.0), item(2, 90, 30.0)])
    assert anomalies(client, hdr(client)).json() == {"items": [], "next_cursor": None}


def test_summary_latest_uses_measured_at_not_last_received(client, post, model):  # noqa: F811
    h = hdr(client)
    post([item(2, 10, 4.0)])                       # terbaru menurut waktu sensor, diterima dulu
    post([item(1, 300, 3.0)])                      # lebih lama, tiba belakangan
    run_all(model)
    card = summary(client, h).json()["shipments"][0]
    last = card["last_measurement"]
    assert card["shipment_id"] == SHIPMENT
    assert last["temperature"] == 4.0
    assert last["received_at"] > last["measured_at"] and last["delay_seconds"] > 0
    assert last["detection"]["label"] in ("Normal", "Anomali")
    assert last["measured_at"].endswith("Z")


def test_summary_delay_reflects_offline_delivery(client, post):
    h = hdr(client)
    post([item(1, 600, 3.0)])                      # diukur 10 jam lalu, baru dikirim
    last = summary(client, h).json()["shipments"][0]["last_measurement"]
    assert 35000 < last["delay_seconds"] < 37000


def test_summary_counts_anomalies_and_only_active_shipments(client, post, model):  # noqa: F811
    h = hdr(client)
    post([item(1, 100, 3.0), item(2, 90, 9.0), item(3, 80, 3.0), item(4, 70, 9.0)])
    run_all(model)
    body = summary(client, h).json()
    assert body["active_shipments"] == 1 and body["anomaly_total"] == 2
    assert body["shipments"][0]["anomaly_count"] == 2
    client.post(BASE + SHIPMENT + "/close", headers=h)
    body = summary(client, h).json()
    assert body == {"active_shipments": 0, "anomaly_total": 0, "shipments": []}


def test_summary_shipment_without_data_has_null_last_measurement(client):
    h = hdr(client)
    card = summary(client, h).json()["shipments"][0]
    assert card["last_measurement"] is None and card["anomaly_count"] == 0


def test_summary_anomaly_count_uses_only_the_latest_result_per_measurement(client, post):
    """Hasil versi model lama tetap tersimpan (D-05), tetapi hitungan memakai yang terbaru."""
    from sqlalchemy import select
    from app.db import SessionLocal
    from app.models import DetectionResult, Measurement

    h = hdr(client)
    post([item(n, 100 - n, 3.0) for n in range(1, 5)])
    now = datetime.now(timezone.utc)
    with SessionLocal() as s:
        ids = [m.id for m in s.scalars(select(Measurement).order_by(Measurement.measured_at))]
        rows = [
            ("ANOMALI", "v1", 0, ids[0]),    # hanya v1: anomali, terhitung
            ("ANOMALI", "v1", 0, ids[1]),    # v1 anomali, v2 normal: tidak terhitung
            ("NORMAL", "v2", 1, ids[1]),
            ("NORMAL", "v1", 0, ids[2]),     # v1 normal, v2 anomali: terhitung
            ("ANOMALI", "v2", 1, ids[2]),
            ("NORMAL", "v1", 0, ids[3]),     # normal saja: tidak terhitung
        ]
        for label, version, minutes, mid in rows:
            s.add(DetectionResult(measurement_id=mid, label=label, model_version=version,
                                  analyzed_at=now + timedelta(minutes=minutes)))
        s.commit()
    body = summary(client, h).json()
    assert body["anomaly_total"] == 2 and body["shipments"][0]["anomaly_count"] == 2
