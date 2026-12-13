import pytest
from sqlalchemy import text

from app.db import SessionLocal
from tests.test_auth import bearer, login, make_user

URL = "/api/v1/ice-calculations"


def hdr(client, role="OPERATOR"):
    make_user("u-" + role.lower(), role)
    return bearer(login(client, "u-" + role.lower()).json()["access_token"])


def body(**kw):
    return {"produk": [{"jenis": "Tuna", "berat_kg": 30}, {"jenis": "Cumi", "berat_kg": 20}],
            "suhu_awal_c": 28, "durasi_jam": 1.5, "suhu_luar_c": 30, **kw}


def row_counts():
    with SessionLocal() as s:
        names = [r[0] for r in s.execute(text(
            "SELECT tablename FROM pg_tables WHERE schemaname = 'public' ORDER BY 1"))]
        return {n: s.execute(text('SELECT count(*) FROM "%s"' % n)).scalar() for n in names}


def test_requires_login(client):
    assert client.post(URL, json=body()).status_code == 401


@pytest.mark.parametrize("role", ["ADMINISTRATOR", "OPERATOR", "MANAJER"])
def test_all_logged_in_roles_can_calculate(client, role):
    r = client.post(URL, headers=hdr(client, role), json=body())
    assert r.status_code == 200
    assert r.json()["es_kg"] == pytest.approx(15.49, abs=0.01)
    assert r.json()["status"] == "AMAN" and r.json()["isi_pct"] == pytest.approx(38.1, abs=0.1)


def test_overload_is_200_with_status(client):
    r = client.post(URL, headers=hdr(client), json=body(
        produk=[{"jenis": "Tongkol", "berat_kg": 100}, {"jenis": "Tuna", "berat_kg": 40}],
        suhu_awal_c=30, durasi_jam=6))
    assert r.status_code == 200 and r.json()["status"] == "OVERLOAD"
    assert r.json()["es_kg"] == pytest.approx(46.08, abs=0.01)


def test_validation_messages_follow_srs(client):
    h = hdr(client)
    r = client.post(URL, headers=h, json=body(produk=[{"jenis": "Tuna", "berat_kg": 0}]))
    assert r.status_code == 422 and r.json()["detail"] == "berat harus lebih dari 0 kg"
    r = client.post(URL, headers=h, json=body(durasi_jam=0))
    assert r.status_code == 422 and r.json()["detail"] == "durasi harus lebih dari 0 jam"
    r = client.post(URL, headers=h, json=body(produk=[{"jenis": "Salmon", "berat_kg": 5}]))
    assert r.status_code == 422 and "Salmon" in r.json()["errors"][0]
    assert client.post(URL, headers=h, json={"produk": []}).status_code == 422       # field wajib hilang
    assert client.post(URL, headers=h, json=body(produk=[])).status_code == 422


def test_calculation_writes_nothing_to_the_database(client):
    h = hdr(client)
    before = row_counts()
    assert client.post(URL, headers=h, json=body()).status_code == 200
    assert client.post(URL, headers=h, json=body(durasi_jam=0)).status_code == 422
    assert row_counts() == before          # termasuk audit_logs: tidak ada penulisan
