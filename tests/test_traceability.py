from tests.conftest import DEVICE, SHIPMENT, item
from tests.test_auth import bearer, login, make_user
from tests.test_detection import make_model, model, run_all  # noqa: F401

BASE = "/api/v1/shipments/"


def hdr(client, role):
    make_user("u-" + role.lower(), role)
    return bearer(login(client, "u-" + role.lower()).json()["access_token"])


def trace(client, h, sid=SHIPMENT):
    return client.get(BASE + sid + "/traceability", headers=h)


def test_auth_and_not_found(client):
    assert client.get(BASE + SHIPMENT + "/traceability").status_code == 401
    assert trace(client, hdr(client, "OPERATOR"), "SHP-0-0").status_code == 404


def test_full_history_with_devices_summary_and_detection(client, post, model):  # noqa: F811
    h = hdr(client, "OPERATOR")
    post([item(1, 100, 3.0), item(3, 80, 9.0)])
    post([item(2, 90, 3.0)])                        # data terlambat, harus di posisi kronologis
    run_all(model)
    post([item(4, 10, 3.0)])                        # belum dianalisis
    body = trace(client, h).json()
    assert [m["event_id"] for m in body["measurements"]] == ["EVT-0001", "EVT-0002", "EVT-0003", "EVT-0004"]
    assert body["devices"][0]["device_id"] == DEVICE and body["devices"][0]["detached_at"] is None
    s = body["summary"]
    assert s == {**s, "total_measurements": 4, "analyzed": 3, "not_analyzed": 1, "anomalies": 1}
    assert s["first_measured_at"] < s["last_measured_at"]
    m3 = body["measurements"][2]
    assert m3["detection"]["label"] == "Anomali" and m3["detection"]["model_version"] == "test-v1"
    assert m3["measured_at"] != m3["received_at"]
    assert body["measurements"][3]["detection"]["label"] is None


def test_still_available_after_shipment_closed(client, post, model):  # noqa: F811
    h = hdr(client, "OPERATOR")
    post([item(1, 100, 3.0)])
    run_all(model)
    assert client.post(BASE + SHIPMENT + "/close", headers=h).status_code == 200
    body = trace(client, h).json()
    assert body["shipment"]["status"] == "SELESAI" and body["shipment"]["closed_at"]
    assert body["devices"][0]["detached_at"] is not None
    assert body["summary"]["total_measurements"] == 1


def test_driver_name_follows_role(client):
    adm = hdr(client, "ADMINISTRATOR")
    mgr = hdr(client, "MANAJER")
    sid = client.post("/api/v1/shipments", headers=adm,
                      json={"commodity_type": "Tuna", "driver_name": "Budi"}).json()["shipment_id"]
    assert trace(client, adm, sid).json()["shipment"]["driver_name"] == "Budi"
    assert trace(client, mgr, sid).json()["shipment"]["driver_name"] is None
    assert "Budi" not in trace(client, mgr, sid).text


def test_empty_shipment_has_empty_history(client):
    body = trace(client, hdr(client, "MANAJER")).json()
    assert body["measurements"] == [] and body["summary"]["first_measured_at"] is None
    assert body["summary"]["total_measurements"] == 0
