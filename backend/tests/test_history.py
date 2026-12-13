from datetime import datetime, timedelta, timezone

from sqlalchemy import text

from app.db import SessionLocal
from tests.conftest import SHIPMENT, item
from tests.test_auth import bearer, login, make_user
from tests.test_detection import make_model, model, run_all  # noqa: F401

BASE = "/api/v1/shipments/"


def hdr(client, role="OPERATOR"):
    make_user("u-" + role.lower(), role)
    return bearer(login(client, "u-" + role.lower()).json()["access_token"])


def measurements(client, h, query="", sid=SHIPMENT):
    return client.get(BASE + sid + "/measurements" + query, headers=h)


def test_requires_login_and_all_roles_can_read(client):
    assert client.get(BASE + SHIPMENT + "/measurements").status_code == 401
    for role in ("ADMINISTRATOR", "OPERATOR", "MANAJER"):
        assert measurements(client, hdr(client, role)).status_code == 200


def test_unknown_shipment_404_and_bad_params_422(client):
    h = hdr(client)
    assert measurements(client, h, sid="SHP-0-0").status_code == 404
    assert measurements(client, h, "?cursor=bukan-cursor").status_code == 422
    assert measurements(client, h, "?limit=0").status_code == 422
    assert measurements(client, h, "?limit=501").status_code == 422
    assert measurements(client, h, "?from=2026-01-01T00:00:00").status_code == 422   # tanpa zona waktu


def test_late_data_appears_in_chronological_position_with_both_timestamps(client, post):
    h = hdr(client)
    post([item(1, 60, 3.0), item(3, 20, 3.0)])
    post([item(2, 40, 3.0)])                       # tiba belakangan, diukur di tengah
    body = measurements(client, h).json()
    assert [i["event_id"] for i in body["items"]] == ["EVT-0001", "EVT-0002", "EVT-0003"]
    late = body["items"][1]
    assert late["received_at"] > body["items"][2]["received_at"]
    assert late["measured_at"] < body["items"][2]["measured_at"]
    assert late["delay_seconds"] > 0 and late["time_flag"] == "NORMAL"
    assert late["measured_at"].endswith("Z") and late["received_at"].endswith("Z")
    assert isinstance(late["temperature"], float)


def test_label_is_null_until_analyzed_then_has_version_and_time(client, post, model):  # noqa: F811
    h = hdr(client)
    post([item(1, 60, 3.0), item(2, 50, 9.0)])
    before = measurements(client, h).json()["items"]
    assert all(i["detection"] == {"label": None, "model_version": None, "analyzed_at": None}
               for i in before)
    run_all(model)
    after = measurements(client, h).json()["items"]
    assert [i["detection"]["label"] for i in after] == ["Normal", "Anomali"]
    assert after[0]["detection"]["model_version"] == "test-v1"
    assert after[0]["detection"]["analyzed_at"].endswith("Z")


def test_pagination_cursor_has_no_gaps_or_duplicates(client, post):
    h = hdr(client)
    # dua pengukuran dengan measured_at sama untuk menguji pemutus seri
    ts = (datetime.now(timezone.utc) - timedelta(minutes=30)).isoformat()
    post([item(n, 100 - n, 3.0) for n in range(1, 6)])
    post([{"event_id": "TIE-A", "measured_at": ts, "temperature": 3},
          {"event_id": "TIE-B", "measured_at": ts, "temperature": 3}])
    seen, cursor, pages = [], None, 0
    while True:
        q = "?limit=2" + ("&cursor=" + cursor if cursor else "")
        body = measurements(client, h, q).json()
        seen += [i["event_id"] for i in body["items"]]
        pages += 1
        cursor = body["next_cursor"]
        if not cursor:
            break
    assert pages == 4 and len(seen) == 7 and len(set(seen)) == 7
    full = [i["event_id"] for i in measurements(client, h).json()["items"]]
    assert seen == full


def test_range_filter_is_inclusive_on_measured_at(client, post):
    h = hdr(client)
    now = datetime.now(timezone.utc)
    post([item(1, 90, 3.0), item(2, 60, 3.0), item(3, 30, 3.0)])
    frm = (now - timedelta(minutes=70)).isoformat().replace("+00:00", "Z")
    to = (now - timedelta(minutes=45)).isoformat().replace("+00:00", "Z")
    ids = [i["event_id"] for i in measurements(client, h, "?from=%s&to=%s" % (frm, to)).json()["items"]]
    assert ids == ["EVT-0002"]


def test_first_page_uses_shipment_measured_index(post):
    # Banyak baris, lalu periksa rencana kueri memakai (shipment_id, measured_at). Perencana
    # diberi insentif (seqscan mati) karena tabel tes kecil; yang diuji adalah indeks bisa dipakai.
    post([item(1, 10)])
    with SessionLocal() as s:
        s.execute(text(
            "INSERT INTO sync_logs (device_id, received_at, items_total, items_accepted, "
            "items_duplicate, items_rejected) VALUES ('IOT-001', now(), 5000, 5000, 0, 0)"))
        s.execute(text(
            "INSERT INTO measurements (event_id, device_id, shipment_id, sync_log_id, measured_at, "
            "received_at, temperature_c) SELECT 'B-' || g, 'IOT-001', 'SHP-2026-001', "
            "(SELECT max(id) FROM sync_logs), now() - (g || ' minutes')::interval, now(), 3 "
            "FROM generate_series(1, 5000) g"))
        s.execute(text("ANALYZE measurements"))
        s.execute(text("SET LOCAL enable_seqscan = off"))
        plan = "\n".join(r[0] for r in s.execute(text(
            "EXPLAIN SELECT * FROM measurements WHERE shipment_id = 'SHP-2026-001' "
            "ORDER BY measured_at, id LIMIT 101")))
        s.rollback()
    assert "ix_measurements_shipment_measured" in plan


def test_coordinates_returned_only_when_complete_and_valid(client, post):
    h = hdr(client)
    ts = lambda n: (datetime.now(timezone.utc) - timedelta(minutes=n)).isoformat()  # noqa: E731
    post([
        {"event_id": "G1", "measured_at": ts(50), "temperature": 3, "latitude": -6.2088, "longitude": 106.8456},
        {"event_id": "G2", "measured_at": ts(40), "temperature": 3},
        {"event_id": "G3", "measured_at": ts(30), "temperature": 3, "latitude": -6.2},      # tidak lengkap
        {"event_id": "G4", "measured_at": ts(20), "temperature": 3, "latitude": 95, "longitude": 10},  # di luar rentang
    ])
    items = {i["event_id"]: i for i in measurements(client, h).json()["items"]}
    assert (items["G1"]["latitude"], items["G1"]["longitude"]) == (-6.2088, 106.8456)
    assert (items["G2"]["latitude"], items["G2"]["longitude"]) == (None, None)
    assert (items["G3"]["latitude"], items["G3"]["longitude"]) == (None, None)
    assert "G4" not in items                            # ditolak saat penerimaan; tidak pernah tersimpan
