import os

os.environ["DATABASE_URL"] = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+psycopg://coldchain:coldchain@localhost:5432/coldchain_test")

from datetime import datetime, timedelta, timezone  # noqa: E402

import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.db import SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Device, Shipment, ShipmentDevice, User  # noqa: E402
from app.security import hash_credential  # noqa: E402

KEY = "kunci-uji-perangkat"
DEVICE = "IOT-001"
SHIPMENT = "SHP-2026-001"
ATTACHED = datetime.now(timezone.utc) - timedelta(days=2)


@pytest.fixture(scope="session", autouse=True)
def schema():
    cfg = Config("alembic.ini")
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")
    yield


@pytest.fixture(autouse=True)
def clean_db(schema):
    with engine.begin() as conn:
        conn.execute(text(
            "TRUNCATE audit_logs, detection_results, analysis_jobs, measurements, sync_logs, "
            "shipment_devices, devices, shipments, user_sessions, users RESTART IDENTITY CASCADE"))
    with SessionLocal() as s:
        user = User(username="admin", full_name="Admin", password_hash="x", role="ADMINISTRATOR")
        s.add(user)
        s.flush()
        s.add(Shipment(shipment_id=SHIPMENT, commodity_type="Tuna", created_by=user.id))
        s.add(Device(device_id=DEVICE, credential_hash=hash_credential(KEY)))
        s.flush()
        s.add(ShipmentDevice(shipment_id=SHIPMENT, device_id=DEVICE, attached_at=ATTACHED))
        s.commit()


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def post(client):
    def _post(measurements, device=DEVICE, shipment=SHIPMENT, key=KEY):
        headers = {"X-Device-Key": key} if key is not None else {}
        return client.post("/api/v1/measurements", headers=headers, json={
            "device_id": device, "shipment_id": shipment, "measurements": measurements})
    return _post


def item(n, minutes_ago=60, temp=3.2, **extra):
    ts = datetime.now(timezone.utc) - timedelta(minutes=minutes_ago)
    return {"event_id": "EVT-%04d" % n, "measured_at": ts.isoformat(), "temperature": temp,
            "humidity": 75.4, **extra}
