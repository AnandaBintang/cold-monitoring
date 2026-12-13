import pytest
from fastapi.testclient import TestClient

from app.config import parse_cors_origins
from app.main import create_app

ALLOWED = "https://dashboard.example.com"


def preflight(client, origin):
    return client.options("/api/v1/shipments", headers={
        "Origin": origin, "Access-Control-Request-Method": "GET",
        "Access-Control-Request-Headers": "Authorization"})


def test_cors_is_off_by_default():
    client = TestClient(create_app([]))
    r = preflight(client, ALLOWED)
    assert "access-control-allow-origin" not in r.headers


def test_allowed_origin_gets_headers_and_others_do_not():
    client = TestClient(create_app([ALLOWED]))
    ok = preflight(client, ALLOWED)
    assert ok.status_code == 200 and ok.headers["access-control-allow-origin"] == ALLOWED
    assert "access-control-allow-credentials" not in ok.headers
    assert "DELETE" not in ok.headers["access-control-allow-methods"]
    bad = preflight(client, "https://evil.example.net")
    assert bad.status_code == 400 and "access-control-allow-origin" not in bad.headers


def test_simple_request_from_allowed_origin_is_readable():
    client = TestClient(create_app([ALLOWED]))
    r = client.get("/openapi.json", headers={"Origin": ALLOWED})
    assert r.headers["access-control-allow-origin"] == ALLOWED


def test_parse_accepts_list_and_ignores_blanks():
    assert parse_cors_origins("") == []
    assert parse_cors_origins(" http://localhost:5173 , https://a.example.com ,") == [
        "http://localhost:5173", "https://a.example.com"]


@pytest.mark.parametrize("bad", ["*", "https://*.example.com", "https://a.example.com/", "a.example.com",
                                 "ftp://a.example.com", "https://a.example.com/path"])
def test_parse_rejects_wildcards_and_malformed_origins(bad):
    with pytest.raises(ValueError):
        parse_cors_origins(bad)
