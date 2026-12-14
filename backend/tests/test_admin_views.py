"""Perangkat aktif/nonaktif, daftar perangkat dengan pemakainya, riwayat aktivitas, riwayat kiriman data."""
from sqlalchemy import select

from app.db import SessionLocal
from app.models import AuditLog, Device
from tests.conftest import DEVICE, SHIPMENT, item
from tests.test_auth import bearer, login, make_user
from tests.test_devices import headers

API = "/api/v1/"


def test_device_list_says_which_active_shipment_uses_it(client):
    h = headers(client)
    client.post(API + "devices", headers=h, json={"device_id": "FREE-1"})
    rows = {d["device_id"]: d for d in client.get(API + "devices", headers=h).json()}
    assert rows[DEVICE]["active_shipment_id"] == SHIPMENT
    assert rows["FREE-1"]["active_shipment_id"] is None
    client.post(API + "shipments/%s/close" % SHIPMENT, headers=h)
    rows = {d["device_id"]: d for d in client.get(API + "devices", headers=h).json()}
    assert rows[DEVICE]["active_shipment_id"] is None        # pengiriman selesai: perangkat bebas


def test_deactivated_device_is_rejected_and_reactivation_restores_it(client, post):
    h = headers(client)
    assert post([item(1)]).status_code == 200
    r = client.put(API + "devices/" + DEVICE, headers=h, json={"is_active": False})
    assert r.status_code == 200 and r.json()["is_active"] is False
    assert post([item(2)]).status_code == 401
    assert client.put(API + "devices/" + DEVICE, headers=h, json={"is_active": True}).json()["is_active"]
    assert post([item(3)]).status_code == 200
    with SessionLocal() as s:
        actions = [a.action for a in s.scalars(select(AuditLog).order_by(AuditLog.id))]
        assert "device_deactivated" in actions and "device_activated" in actions
        assert s.get(Device, DEVICE).is_active


def test_device_update_is_admin_only_and_404_for_unknown(client):
    for role in ("OPERATOR", "MANAJER"):
        assert client.put(API + "devices/" + DEVICE, headers=headers(client, role),
                          json={"is_active": False}).status_code == 403
    assert client.put(API + "devices/NOPE", headers=headers(client),
                      json={"is_active": False}).status_code == 404


def test_audit_log_is_admin_only_newest_first_and_names_the_actor(client):
    for role in ("OPERATOR", "MANAJER"):
        assert client.get(API + "audit-logs", headers=headers(client, role)).status_code == 403
    assert client.get(API + "audit-logs").status_code == 401
    h = headers(client)
    client.post(API + "devices", headers=h, json={"device_id": "AUD-1"})
    client.put(API + "devices/AUD-1", headers=h, json={"is_active": False})
    rows = client.get(API + "audit-logs?limit=5", headers=h).json()
    assert [r["action"] for r in rows][:2] == ["device_deactivated", "device_registered"]
    assert rows[0]["actor_type"] == "USER" and rows[0]["actor_name"]
    assert rows[0]["entity"] == "device" and rows[0]["entity_id"] == "AUD-1"
    assert client.get(API + "audit-logs?limit=1000", headers=h).status_code == 422
    assert "credential" not in client.get(API + "audit-logs", headers=h).text


def test_shipment_syncs_list_batches_of_attached_devices_only(client, post):
    h = headers(client)
    post([item(1), item(2)])
    post([item(1), item(3)])                                   # satu duplikat
    rows = client.get(API + "shipments/%s/syncs" % SHIPMENT, headers=h).json()
    assert len(rows) == 2
    newest, oldest = rows
    assert (oldest["items_total"], oldest["items_accepted"]) == (2, 2)
    assert (newest["items_total"], newest["items_duplicate"], newest["items_accepted"]) == (2, 1, 1)
    assert newest["device_id"] == DEVICE
    # Perangkat lain, bukan di pengiriman ini, tidak ikut.
    client.post(API + "devices", headers=h, json={"device_id": "OTHER"})
    other = client.post(API + "shipments", headers=h, json={"commodity_type": "Udang"}).json()["shipment_id"]
    assert client.get(API + "shipments/%s/syncs" % other, headers=h).json() == []
    assert client.get(API + "shipments/NOPE/syncs", headers=h).status_code == 404
    assert client.get(API + "shipments/%s/syncs" % SHIPMENT).status_code == 401


def test_manager_can_read_syncs(client, post):
    post([item(1)])
    make_user("mgr", "MANAJER")
    token = login(client, "mgr").json()["access_token"]
    assert client.get(API + "shipments/%s/syncs" % SHIPMENT, headers=bearer(token)).status_code == 200
