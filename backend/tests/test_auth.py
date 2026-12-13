from datetime import datetime, timedelta, timezone

from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select, update

from app.api.deps import get_current_user, require_role
from app.db import SessionLocal
from app.models import AuditLog, User, UserSession
from app.security import hash_password

PASSWORD = "kata-sandi-uji"

probe = FastAPI()


@probe.get("/any")
def any_user(user: User = Depends(get_current_user)):
    return {"username": user.username}


@probe.get("/admin-only")
def admin_only(user: User = Depends(require_role("ADMINISTRATOR"))):
    return {"ok": True}


probe_client = TestClient(probe)


def make_user(username="operator1", role="OPERATOR", active=True):
    with SessionLocal() as s:
        s.add(User(username=username, full_name="Uji", role=role, is_active=active,
                   password_hash=hash_password(PASSWORD)))
        s.commit()


def login(client, username="operator1", password=PASSWORD):
    return client.post("/api/v1/auth/login", json={"username": username, "password": password})


def audit_rows():
    with SessionLocal() as s:
        return list(s.scalars(select(AuditLog).order_by(AuditLog.id)))


def bearer(token):
    return {"Authorization": "Bearer " + token}


def test_login_success(client):
    make_user()
    r = login(client)
    assert r.status_code == 200
    body = r.json()
    assert body["token_type"] == "bearer" and body["user"]["role"] == "OPERATOR"
    assert "password_hash" not in r.text
    with SessionLocal() as s:
        row = s.scalar(select(UserSession))
        assert row.token_hash != body["access_token"]  # hanya hash yang disimpan
    assert [a.action for a in audit_rows()] == ["login_success"]


def test_wrong_password_and_unknown_user_have_same_generic_401(client):
    make_user()
    a = login(client, password="salah")
    b = login(client, username="tidak-ada")
    assert a.status_code == b.status_code == 401
    assert a.json() == b.json()
    rows = audit_rows()
    assert [r.action for r in rows] == ["login_failed", "login_failed"]
    assert all(PASSWORD not in (r.detail or "") and "salah" not in (r.detail or "") for r in rows)


def test_inactive_user_cannot_login(client):
    make_user(active=False)
    r = login(client)
    assert r.status_code == 401
    assert r.json() == login(client, password="salah").json()
    with SessionLocal() as s:
        assert s.scalar(select(UserSession)) is None


def test_token_authenticates_and_missing_or_bad_token_is_401(client):
    make_user()
    token = login(client).json()["access_token"]
    assert probe_client.get("/any", headers=bearer(token)).json() == {"username": "operator1"}
    assert probe_client.get("/any").status_code == 401
    assert probe_client.get("/any", headers=bearer("palsu")).status_code == 401
    assert probe_client.get("/any", headers={"Authorization": "Basic " + token}).status_code == 401


def test_expired_token_is_rejected(client):
    make_user()
    token = login(client).json()["access_token"]
    with SessionLocal() as s:
        s.execute(update(UserSession).values(expires_at=datetime.now(timezone.utc) - timedelta(seconds=1)))
        s.commit()
    assert probe_client.get("/any", headers=bearer(token)).status_code == 401


def test_user_deactivated_after_login_loses_access(client):
    make_user()
    token = login(client).json()["access_token"]
    with SessionLocal() as s:
        s.execute(update(User).where(User.username == "operator1").values(is_active=False))
        s.commit()
    assert probe_client.get("/any", headers=bearer(token)).status_code == 401


def test_role_enforcement(client):
    make_user("op", "OPERATOR")
    make_user("adm", "ADMINISTRATOR")
    op = login(client, "op").json()["access_token"]
    adm = login(client, "adm").json()["access_token"]
    assert probe_client.get("/admin-only", headers=bearer(op)).status_code == 403
    assert probe_client.get("/admin-only", headers=bearer(adm)).status_code == 200
    assert probe_client.get("/admin-only").status_code == 401


def test_login_validation_422(client):
    assert client.post("/api/v1/auth/login", json={"username": "x"}).status_code == 422
