from concurrent.futures import ThreadPoolExecutor

from sqlalchemy import select

from app.db import SessionLocal
from app.models import AuditLog, User
from app.security import hash_password
from tests.test_auth import PASSWORD, bearer, login, make_user


def admin_headers(client, username="adm"):
    make_user(username, "ADMINISTRATOR")
    return bearer(login(client, username).json()["access_token"])


def body(**kw):
    return {"username": "baru1", "full_name": "Pengguna Baru", "password": "sandi-panjang",
            "role": "OPERATOR", **kw}


def test_requires_auth_and_administrator_role(client):
    assert client.get("/api/v1/users").status_code == 401
    make_user("op", "OPERATOR")
    h = bearer(login(client, "op").json()["access_token"])
    assert client.get("/api/v1/users", headers=h).status_code == 403
    assert client.post("/api/v1/users", headers=h, json=body()).status_code == 403
    assert client.put("/api/v1/users/1", headers=h, json={"is_active": False}).status_code == 403


def test_create_list_get_never_expose_hash(client):
    h = admin_headers(client)
    r = client.post("/api/v1/users", headers=h, json=body())
    assert r.status_code == 201
    uid = r.json()["id"]
    assert r.json()["is_active"] is True
    for resp in (r, client.get("/api/v1/users", headers=h), client.get(f"/api/v1/users/{uid}", headers=h)):
        assert "hash" not in resp.text and "sandi-panjang" not in resp.text
    assert {u["username"] for u in client.get("/api/v1/users", headers=h).json()} >= {"adm", "baru1"}
    assert client.get("/api/v1/users/99999", headers=h).status_code == 404
    # pengguna baru bisa login dengan kata sandinya
    assert login(client, "baru1", "sandi-panjang").status_code == 200


def test_duplicate_username_409_and_invalid_role_422(client):
    h = admin_headers(client)
    assert client.post("/api/v1/users", headers=h, json=body()).status_code == 201
    assert client.post("/api/v1/users", headers=h, json=body()).status_code == 409
    assert client.post("/api/v1/users", headers=h, json=body(username="x2", role="SUPERUSER")).status_code == 422
    assert client.post("/api/v1/users", headers=h, json=body(username="x3", password="pendek")).status_code == 422


def test_update_fields_and_deactivate_instead_of_delete(client):
    h = admin_headers(client)
    uid = client.post("/api/v1/users", headers=h, json=body()).json()["id"]
    r = client.put(f"/api/v1/users/{uid}", headers=h,
                   json={"full_name": "Nama Baru", "role": "MANAJER", "password": "sandi-baru-123"})
    assert r.status_code == 200 and r.json()["role"] == "MANAJER"
    assert login(client, "baru1", "sandi-panjang").status_code == 401
    token = login(client, "baru1", "sandi-baru-123").json()["access_token"]
    assert client.put(f"/api/v1/users/{uid}", headers=h, json={"is_active": False}).json()["is_active"] is False
    assert login(client, "baru1", "sandi-baru-123").status_code == 401
    assert client.get("/api/v1/users", headers=bearer(token)).status_code == 401
    assert client.put(f"/api/v1/users/{uid}", headers=h, json={"role": "BUKAN"}).status_code == 422
    assert client.put("/api/v1/users/99999", headers=h, json={"is_active": False}).status_code == 404
    assert client.delete(f"/api/v1/users/{uid}", headers=h).status_code == 405


def test_last_active_administrator_cannot_be_deactivated_or_demoted(client):
    h = admin_headers(client)
    with SessionLocal() as s:
        admin_id = s.scalar(select(User.id).where(User.username == "adm"))
    # Admin bawaan conftest (id 1) juga aktif: selama masih ada dua, penonaktifan salah satunya sah.
    assert client.put("/api/v1/users/1", headers=h, json={"is_active": False}).status_code == 200
    for payload in ({"is_active": False}, {"role": "OPERATOR"}):
        assert client.put(f"/api/v1/users/{admin_id}", headers=h, json=payload).status_code == 409
    # dengan administrator kedua, yang pertama boleh diturunkan
    client.post("/api/v1/users", headers=h, json=body(username="adm2", role="ADMINISTRATOR"))
    assert client.put(f"/api/v1/users/{admin_id}", headers=h, json={"role": "OPERATOR"}).status_code == 200


def test_concurrent_demotion_of_two_admins_leaves_one(client):
    ha = admin_headers(client, "a1")
    make_user("a2", "ADMINISTRATOR")
    hb = bearer(login(client, "a2").json()["access_token"])
    client.put("/api/v1/users/1", headers=ha, json={"is_active": False})
    with SessionLocal() as s:
        ids = {u.username: u.id for u in s.scalars(select(User))}

    def go(h, uid):
        return client.put(f"/api/v1/users/{uid}", headers=h, json={"is_active": False}).status_code

    with ThreadPoolExecutor(2) as ex:
        codes = sorted(ex.map(lambda a: go(*a), [(ha, ids["a2"]), (hb, ids["a1"])]))
    # Satu sukses dan satu 409, atau satu sukses lalu yang kedua 401 karena pemintanya sudah nonaktif.
    assert codes[0] == 200 and codes[1] in (401, 409)
    with SessionLocal() as s:
        assert s.scalar(select(User.id).where(User.role == "ADMINISTRATOR", User.is_active.is_(True)))


def test_audit_records_actor_without_secrets(client):
    h = admin_headers(client)
    uid = client.post("/api/v1/users", headers=h, json=body()).json()["id"]
    client.put(f"/api/v1/users/{uid}", headers=h, json={"password": "rahasia-baru-99"})
    with SessionLocal() as s:
        rows = [a for a in s.scalars(select(AuditLog)) if a.action.startswith("user_")]
    assert [r.action for r in rows] == ["user_created", "user_updated"]
    assert all(r.user_id is not None for r in rows)
    assert all("sandi-panjang" not in (r.detail or "") and "rahasia-baru-99" not in (r.detail or "") for r in rows)
    assert "password" in rows[1].detail  # nama field saja
