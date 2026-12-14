from sqlalchemy import select

from app.db import SessionLocal
from app.models import AuditLog, Device
from app.security import verify_credential
from tests.test_auth import bearer, login, make_user


def headers(client, role="ADMINISTRATOR"):
    make_user("u-" + role.lower(), role)
    return bearer(login(client, "u-" + role.lower()).json()["access_token"])


def test_admin_only(client):
    assert client.get("/api/v1/devices").status_code == 401
    operator, manager = headers(client, "OPERATOR"), headers(client, "MANAJER")
    assert client.get("/api/v1/devices", headers=manager).status_code == 403
    assert client.get("/api/v1/devices", headers=operator).status_code == 200   # memilih perangkat
    for h in (operator, manager):
        assert client.post("/api/v1/devices", headers=h, json={"device_id": "X1"}).status_code == 403


def test_register_shows_credential_once_and_stores_hash(client, post):
    h = headers(client)
    r = client.post("/api/v1/devices", headers=h, json={"device_id": "IOT-002", "description": "Boks 2"})
    assert r.status_code == 201
    cred = r.json()["credential"]
    assert len(cred) >= 32
    with SessionLocal() as s:
        d = s.get(Device, "IOT-002")
        assert d.credential_hash != cred and verify_credential(cred, d.credential_hash)
    listing = client.get("/api/v1/devices", headers=h)
    assert "credential" not in listing.text and cred not in listing.text
    assert {d["device_id"] for d in listing.json()} == {"IOT-001", "IOT-002"}
    with SessionLocal() as s:
        row = s.scalars(select(AuditLog).where(AuditLog.action == "device_registered")).one()
        assert row.user_id is not None and cred not in (row.detail or "")


def test_two_registrations_get_different_credentials(client):
    h = headers(client)
    a = client.post("/api/v1/devices", headers=h, json={"device_id": "A1"}).json()["credential"]
    b = client.post("/api/v1/devices", headers=h, json={"device_id": "B1"}).json()["credential"]
    assert a != b


def test_duplicate_409_and_invalid_422(client):
    h = headers(client)
    assert client.post("/api/v1/devices", headers=h, json={"device_id": "IOT-001"}).status_code == 409
    assert client.post("/api/v1/devices", headers=h, json={"device_id": ""}).status_code == 422
    assert client.post("/api/v1/devices", headers=h, json={"device_id": "a b"}).status_code == 422
