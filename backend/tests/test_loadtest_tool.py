from datetime import datetime, timedelta, timezone

from tests.test_auth import make_user
from tools import loadtest


def test_percentile_nearest_rank():
    values = [0.1, 0.2, 0.3, 0.4, 1.0]
    assert loadtest.percentile(values, 50) == 0.3
    assert loadtest.percentile(values, 100) == 1.0
    assert loadtest.percentile([0.5], 95) == 0.5


def test_setup_creates_attached_devices_whose_keys_are_usable(client):
    make_user("lt-admin", "ADMINISTRATOR")
    devs = loadtest.setup(2, "T")
    assert [d["device_id"] for d in devs] == ["LT-T-00", "LT-T-01"]
    d = devs[0]
    r = client.post("/api/v1/measurements", headers={"X-Device-Key": d["key"]}, json={
        "device_id": d["device_id"], "shipment_id": d["shipment_id"],
        "measurements": [{"event_id": "E1", "measured_at": (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat(), "temperature": 3.0}]})
    assert r.status_code == 200 and r.json()["accepted"] == ["E1"]
    assert loadtest.db_count(devs) == (1, 0)
