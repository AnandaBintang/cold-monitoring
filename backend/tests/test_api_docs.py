"""Menjaga kontrak: docs/openapi.json dan indeks di docs/API.md harus selalu sama dengan kode."""
import re
from pathlib import Path

from app.main import app
from tools.export_openapi import render

ROOT = Path(__file__).resolve().parent.parent.parent    # akar repository (docs/ ada di sini)
PREFIX = "/api/v1"


def _norm(path: str) -> str:
    return re.sub(r"\{[^}]+\}", "{}", path)


def test_committed_openapi_matches_the_app():
    committed = (ROOT / "docs" / "openapi.json").read_text()
    assert committed == render(), "Jalankan: python -m tools.export_openapi (dari backend/)"


def test_api_md_index_lists_exactly_the_openapi_endpoints():
    text = (ROOT / "docs" / "API.md").read_text()
    index = text[text.index("## 3. Indeks endpoint"):text.index("## 4. Hak akses")]
    documented = {(m, _norm(p)) for m, p in re.findall(r"^\| (GET|POST|PUT|DELETE) \| `([^`]+)`", index, re.M)}
    actual = {(m.upper(), _norm(p[len(PREFIX):]))
              for p, ops in app.openapi()["paths"].items() for m in ops}
    assert documented == actual


def test_security_schemes_and_tags_are_declared():
    spec = app.openapi()
    assert {"HTTPBearer", "APIKeyHeader"} <= set(spec["components"]["securitySchemes"])
    for ops in spec["paths"].values():
        for op in ops.values():
            assert op.get("tags")


def test_protected_endpoints_declare_security():
    paths = app.openapi()["paths"]
    assert paths[PREFIX + "/shipments"]["get"]["security"] == [{"HTTPBearer": []}]
    assert paths[PREFIX + "/measurements"]["post"]["security"] == [{"APIKeyHeader": []}]
    assert "security" not in paths[PREFIX + "/auth/login"]["post"]
