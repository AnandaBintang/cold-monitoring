import pytest
from sqlalchemy import func, select

from app.db import SessionLocal
from app.models import AuditLog, Device, Shipment, User
from tests.test_auth import login
from tools.create_admin import create_admin


def test_creates_admin_who_can_log_in_without_demo_data(client):
    def counts():
        with SessionLocal() as s:
            return [s.scalar(select(func.count()).select_from(t)) for t in (Device, Shipment)]

    before = counts()
    create_admin("pemilik", "Pemilik Sistem", "kata-sandi-kuat")
    assert counts() == before          # tidak menambah perangkat atau pengiriman
    assert login(client, "pemilik", "kata-sandi-kuat").status_code == 200
    with SessionLocal() as s:
        assert s.scalar(select(User).where(User.username == "pemilik")).role == "ADMINISTRATOR"
        assert s.scalar(select(AuditLog).where(AuditLog.action == "admin_bootstrapped")) is not None


def test_rejects_short_password_and_duplicate_username(client):
    with pytest.raises(SystemExit):
        create_admin("pendek", "X", "1234567")
    create_admin("ganda", "X", "kata-sandi-kuat")
    with pytest.raises(SystemExit):
        create_admin("ganda", "X", "kata-sandi-kuat")
