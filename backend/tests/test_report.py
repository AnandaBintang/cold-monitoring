import csv
import io
import re

from tests.conftest import SHIPMENT, item
from tests.test_auth import bearer, login, make_user
from tests.test_detection import make_model, model, run_all  # noqa: F401

BASE = "/api/v1/shipments/"


def hdr(client, role="OPERATOR"):
    make_user("u-" + role.lower(), role)
    return bearer(login(client, "u-" + role.lower()).json()["access_token"])


def rows(resp):
    return list(csv.DictReader(io.StringIO(resp.text.lstrip("\ufeff"))))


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
    assert [d["ID kejadian"] for d in data] == ["EVT-0001", "EVT-0002", "EVT-0003", "EVT-0004"]
    assert data[2]["Status"] == "Anomali" and data[2]["Versi model"] == "test-v1"
    assert data[3]["Status"] == "Belum dianalisis" and data[3]["Versi model"] == ""
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}", data[0]["Diukur pada (WIB)"])
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}", data[0]["Diterima server pada (WIB)"])
    assert data[0]["Keterlambatan"] == "1 jam 40 menit" and data[3]["Keterlambatan"] == "10 menit"
    assert data[0]["Suhu (°C)"] == "3.0"
    assert list(data[0]) == [
        "ID Pengiriman", "ID Perangkat", "Diukur pada (WIB)", "Diterima server pada (WIB)", "Keterlambatan",
        "Suhu (°C)", "Kelembapan (%)", "Status", "Garis lintang", "Garis bujur", "Getaran", "Cahaya (lux)",
        "Catatan waktu", "ID kejadian", "Versi model"]


def test_csv_starts_with_bom_so_excel_reads_utf8(client):
    r = client.get(BASE + SHIPMENT + "/report", headers=hdr(client))
    assert r.content.startswith(b"\xef\xbb\xbf") and "°C" in r.text


def test_times_are_shown_in_wib_not_utc(client, post):
    from app.models import Measurement
    from app.db import SessionLocal
    post([item(1, 30, 3.0)])
    with SessionLocal() as s:
        utc = s.query(Measurement).one().measured_at
    shown = rows(client.get(BASE + SHIPMENT + "/report", headers=hdr(client)))[0]["Diukur pada (WIB)"]
    assert shown[11:13] == "%02d" % ((utc.hour + 7) % 24)


def test_delay_wording_is_plain_indonesian():
    from app.services.reports import format_delay
    assert format_delay(5410) == "1 jam 30 menit"
    assert format_delay(6 * 3600) == "6 jam"
    assert format_delay(125) == "2 menit"
    assert format_delay(3) == "kurang dari 1 menit" and format_delay(-5) == "kurang dari 1 menit"
    assert format_delay(2 * 86400 + 3600) == "2 hari 1 jam"


def test_report_does_not_leak_driver_name_and_empty_shipment_has_only_header(client):
    r = client.get(BASE + SHIPMENT + "/report", headers=hdr(client, "MANAJER"))
    assert r.text.strip().count("\n") == 0 and r.text.lstrip("\ufeff").startswith("ID Pengiriman,")
    assert "driver" not in r.text.lower()


def test_formula_injection_in_device_text_is_neutralised(client, post):
    post([{**item(1, 30, 3.0), "event_id": "=HYPERLINK(\"http://x\")"},
          {**item(2, 20, 3.0), "event_id": "-2+3"}, {**item(3, 10, 3.0), "event_id": "aman"}])
    data = rows(client.get(BASE + SHIPMENT + "/report", headers=hdr(client)))
    ids = [d["ID kejadian"] for d in data]
    assert ids[0].startswith("'=") and ids[1] == "'-2+3" and ids[2] == "aman"
    assert data[0]["Suhu (°C)"] == "3.0"                     # angka tidak diberi kutip


def test_coordinates_in_csv_only_when_valid(client, post):
    post([{**item(1, 30, 3.0), "latitude": -6.2, "longitude": 106.8}, item(2, 20, 3.0)])
    data = rows(client.get(BASE + SHIPMENT + "/report", headers=hdr(client)))
    assert (data[0]["Garis lintang"], data[0]["Garis bujur"]) == ("-6.2", "106.8")
    assert (data[1]["Garis lintang"], data[1]["Garis bujur"]) == ("", "")


def test_device_clock_ahead_is_explained_in_plain_words(client, post):
    post([item(1, -30, 3.0), item(2, 20, 3.0)])
    data = rows(client.get(BASE + SHIPMENT + "/report", headers=hdr(client)))
    notes = {d["ID kejadian"]: d["Catatan waktu"] for d in data}
    assert notes["EVT-0001"] == "Jam perangkat lebih cepat dari server" and notes["EVT-0002"] == ""
