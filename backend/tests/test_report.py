import csv
import io

from tests.conftest import SHIPMENT, item
from tests.test_auth import bearer, login, make_user
from tests.test_detection import make_model, model, run_all  # noqa: F401

BASE = "/api/v1/shipments/"


def hdr(client, role="OPERATOR"):
    make_user("u-" + role.lower(), role)
    return bearer(login(client, "u-" + role.lower()).json()["access_token"])


def rows(resp):
    return list(csv.DictReader(io.StringIO(resp.text)))


def test_requires_login_and_404(client):
    h = hdr(client)
    assert client.get(BASE + SHIPMENT + "/report").status_code == 401
    assert client.get(BASE + "SHP-0-0/report", headers=h).status_code == 404
    assert client.get(BASE + SHIPMENT + "/report?format=pdf", headers=h).status_code == 422


def test_csv_download_headers_and_chronological_rows(client, post, model):  # noqa: F811
    h = hdr(client, "MANAJER")
    post([item(1, 100, 3.0), item(3, 80, 9.0)])
    post([item(2, 90, 3.0)])                                   # tiba belakangan
    run_all(model)
    post([item(4, 10, 3.0)])                                   # belum dianalisis
    r = client.get(BASE + SHIPMENT + "/report", headers=h)
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/csv")
    assert r.headers["content-disposition"] == 'attachment; filename="%s.csv"' % SHIPMENT
    data = rows(r)
    assert [d["event_id"] for d in data] == ["EVT-0001", "EVT-0002", "EVT-0003", "EVT-0004"]
    assert data[2]["label"] == "Anomali" and data[2]["model_version"] == "test-v1"
    assert data[3]["label"] == "" and data[3]["model_version"] == ""   # belum dianalisis
    assert data[0]["measured_at"].endswith("Z") and data[0]["received_at"].endswith("Z")
    assert float(data[0]["delay_seconds"]) > 0 and data[0]["temperature"] == "3.0"
    assert list(data[0]) == [
        "shipment_id", "device_id", "event_id", "measured_at", "received_at", "delay_seconds",
        "time_flag", "temperature", "humidity", "vibration", "light_lux", "latitude", "longitude",
        "label", "model_version", "analyzed_at"]


def test_report_does_not_leak_driver_name_and_empty_shipment_has_only_header(client):
    r = client.get(BASE + SHIPMENT + "/report", headers=hdr(client, "MANAJER"))
    assert r.text.strip().count("\n") == 0 and r.text.startswith("shipment_id,")
    assert "driver" not in r.text.lower()


def test_formula_injection_in_device_text_is_neutralised(client, post):
    post([{**item(1, 30, 3.0), "event_id": "=HYPERLINK(\"http://x\")"},
          {**item(2, 20, 3.0), "event_id": "-2+3"}, {**item(3, 10, 3.0), "event_id": "aman"}])
    data = rows(client.get(BASE + SHIPMENT + "/report", headers=hdr(client)))
    ids = [d["event_id"] for d in data]
    assert ids[0].startswith("'=") and ids[1] == "'-2+3" and ids[2] == "aman"
    assert data[0]["temperature"] == "3.0"                     # angka tidak diberi kutip


def test_coordinates_in_csv_only_when_valid(client, post):
    post([{**item(1, 30, 3.0), "latitude": -6.2, "longitude": 106.8}, item(2, 20, 3.0)])
    data = rows(client.get(BASE + SHIPMENT + "/report", headers=hdr(client)))
    assert (data[0]["latitude"], data[0]["longitude"]) == ("-6.2", "106.8")
    assert (data[1]["latitude"], data[1]["longitude"]) == ("", "")
