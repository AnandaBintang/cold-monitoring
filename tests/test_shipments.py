import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.db import SessionLocal
from app.models import AuditLog, Device, ShipmentDevice
from tests.conftest import DEVICE, SHIPMENT
from tests.test_auth import bearer, login, make_user

BASE = "/api/v1/shipments"


def as_role(client, role):
    name = "u-" + role.lower()
    make_user(name, role)
    return bearer(login(client, name).json()["access_token"])


def new(client, h, **kw):
    return client.post(BASE, headers=h, json={"commodity_type": "Tuna", "temp_min_c": -20,
                                              "temp_max_c": -18, "driver_name": "Budi", **kw})


def test_roles(client):
    assert client.get(BASE).status_code == 401
    adm, op, mgr = (as_role(client, r) for r in ("ADMINISTRATOR", "OPERATOR", "MANAJER"))
    assert new(client, adm).status_code == 201 and new(client, op).status_code == 201
    assert new(client, mgr).status_code == 403
    assert client.put(BASE + "/" + SHIPMENT, headers=mgr, json={"origin": "x"}).status_code == 403
    assert client.post(BASE + "/" + SHIPMENT + "/close", headers=mgr).status_code == 403
    assert client.get(BASE, headers=mgr).status_code == 200


def test_id_format_and_sequence(client):
    h = as_role(client, "OPERATOR")
    year = datetime.now(timezone.utc).year
    r = new(client, h)
    # Seed conftest memakai SHP-2026-001, jadi nomor berikutnya melanjutkan urutan.
    assert re.fullmatch(r"SHP-%d-\d{3}" % year, r.json()["shipment_id"])
    ids = [new(client, h).json()["shipment_id"] for _ in range(3)]
    nums = [int(i.rsplit("-", 1)[1]) for i in ids]
    assert nums == sorted(nums) and len(set(nums)) == 3
    assert r.json()["status"] == "AKTIF" and r.json()["closed_at"] is None


def test_concurrent_creates_get_unique_ids(client):
    h = as_role(client, "OPERATOR")
    with ThreadPoolExecutor(8) as ex:
        res = list(ex.map(lambda _: new(client, h), range(8)))
    assert all(r.status_code == 201 for r in res)
    ids = [r.json()["shipment_id"] for r in res]
    assert len(set(ids)) == 8


def test_invalid_input_422(client):
    h = as_role(client, "OPERATOR")
    assert new(client, h, temp_min_c=5, temp_max_c=1).status_code == 422
    assert client.post(BASE, headers=h, json={}).status_code == 422
    assert client.post(BASE, headers=h, json={"commodity_type": "Tuna", "temp_min_c": 999}).status_code == 422


def test_update_active_and_range_check(client):
    h = as_role(client, "OPERATOR")
    r = client.put(BASE + "/" + SHIPMENT, headers=h, json={"origin": "Jakarta", "temp_max_c": 4})
    assert r.status_code == 200 and r.json()["origin"] == "Jakarta"
    assert client.put(BASE + "/" + SHIPMENT, headers=h, json={"temp_min_c": 10}).status_code == 422
    assert client.put(BASE + "/SHP-0-0", headers=h, json={"origin": "x"}).status_code == 404


def test_close_sets_closed_at_detaches_and_blocks_update(client):
    h = as_role(client, "OPERATOR")
    r = client.post(BASE + "/" + SHIPMENT + "/close", headers=h)
    assert r.status_code == 200 and r.json()["status"] == "SELESAI" and r.json()["closed_at"]
    with SessionLocal() as s:
        link = s.get(ShipmentDevice, (SHIPMENT, DEVICE))
        assert link.detached_at is not None
    assert client.put(BASE + "/" + SHIPMENT, headers=h, json={"origin": "x"}).status_code == 409
    assert client.post(BASE + "/" + SHIPMENT + "/close", headers=h).status_code == 409
    with SessionLocal() as s:
        actions = [a.action for a in s.scalars(select(AuditLog))]
    assert "shipment_closed" in actions


def test_manager_does_not_see_driver_name_and_filter(client):
    op = as_role(client, "OPERATOR")
    mgr = as_role(client, "MANAJER")
    new(client, op)
    client.post(BASE + "/" + SHIPMENT + "/close", headers=op)
    rows = client.get(BASE, headers=mgr).json()
    assert rows and all(r["driver_name"] is None for r in rows)
    assert any(r["driver_name"] == "Budi" for r in client.get(BASE, headers=op).json())
    assert [r["status"] for r in client.get(BASE + "?status=SELESAI", headers=op).json()] == ["SELESAI"]
    assert client.get(BASE + "?status=X", headers=op).status_code == 422


def mk_device(client, h_admin, device_id):
    r = client.post("/api/v1/devices", headers=h_admin, json={"device_id": device_id})
    assert r.status_code == 201
    return r.json()["credential"]


def test_attach_validations(client):
    adm = as_role(client, "ADMINISTRATOR")
    mgr = as_role(client, "MANAJER")
    sid = new(client, adm).json()["shipment_id"]
    url = BASE + "/" + sid + "/devices"
    mk_device(client, adm, "IOT-NEW")
    assert client.post(url, headers=mgr, json={"device_id": "IOT-NEW"}).status_code == 403
    assert client.post(url, headers=adm, json={"device_id": "TIDAK-ADA"}).status_code == 422
    with SessionLocal() as s:
        s.get(Device, "IOT-NEW").is_active = False
        s.commit()
    assert client.post(url, headers=adm, json={"device_id": "IOT-NEW"}).status_code == 422
    assert client.post(BASE + "/SHP-0-0/devices", headers=adm, json={"device_id": "IOT-NEW"}).status_code == 404
    # IOT-001 masih terpasang aktif di SHIPMENT
    assert client.post(url, headers=adm, json={"device_id": DEVICE}).status_code == 409
    future = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
    with SessionLocal() as s:
        s.get(Device, "IOT-NEW").is_active = True
        s.commit()
    assert client.post(url, headers=adm, json={"device_id": "IOT-NEW", "attached_at": future}).status_code == 422
    assert client.post(url, headers=adm, json={"device_id": "IOT-NEW", "attached_at": "2026-01-01T00:00:00"}).status_code == 422


def test_attach_then_ingest_range_and_reattach_after_close(client, post):
    adm = as_role(client, "ADMINISTRATOR")
    key = mk_device(client, adm, "IOT-NEW")
    sid = new(client, adm).json()["shipment_id"]
    attached = datetime.now(timezone.utc) - timedelta(hours=2)
    r = client.post(BASE + "/" + sid + "/devices", headers=adm,
                    json={"device_id": "IOT-NEW", "attached_at": attached.isoformat()})
    assert r.status_code == 201 and r.json()["detached_at"] is None
    inside = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
    before = (datetime.now(timezone.utc) - timedelta(hours=3)).isoformat()
    res = post([{"event_id": "E1", "measured_at": inside, "temperature": 3},
                {"event_id": "E2", "measured_at": before, "temperature": 3}],
               device="IOT-NEW", shipment=sid, key=key).json()
    assert res["accepted"] == ["E1"] and res["rejected"][0]["event_id"] == "E2"
    # tutup pengiriman lama melepas perangkat; perangkat bisa dipasang ke pengiriman baru
    client.post(BASE + "/" + sid + "/close", headers=adm)
    sid2 = new(client, adm).json()["shipment_id"]
    assert client.post(BASE + "/" + sid2 + "/devices", headers=adm, json={"device_id": "IOT-NEW"}).status_code == 201
    # pengiriman SELESAI tidak menerima pemasangan
    assert client.post(BASE + "/" + sid + "/devices", headers=adm, json={"device_id": DEVICE}).status_code == 409


def test_concurrent_attach_only_one_wins(client):
    adm = as_role(client, "ADMINISTRATOR")
    mk_device(client, adm, "IOT-RACE")
    a = new(client, adm).json()["shipment_id"]
    b = new(client, adm).json()["shipment_id"]
    with ThreadPoolExecutor(2) as ex:
        codes = sorted(ex.map(lambda sid: client.post(BASE + "/" + sid + "/devices", headers=adm,
                                                      json={"device_id": "IOT-RACE"}).status_code, [a, b]))
    assert codes == [201, 409]
