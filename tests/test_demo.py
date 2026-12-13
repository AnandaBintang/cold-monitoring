import re

from sqlalchemy import select

from app.db import SessionLocal
from app.ml.model import DetectionModel
from app.models import AuditLog
from app.services import detection
from tests.test_auth import PASSWORD, make_user
from tests.test_detection import make_model
from tools.demo import run_demo


def test_demo_scenario_runs_end_to_end(client, tmp_path):
    make_user("demo-admin", "ADMINISTRATOR")
    model = DetectionModel.load(make_model(tmp_path))

    def process():
        with SessionLocal() as s:
            detection.drain(s, lambda: model)

    lines = []
    summary = run_demo(client, "demo-admin", PASSWORD, process, out=lines.append)
    text = "\n".join(lines)

    assert summary["total"] == 33                                  # 30 tertumpuk + 3 terlambat
    assert summary["backlog_delay_seconds"] > 5 * 3600             # diukur jam lalu, diterima sekarang
    assert "Diukur pada" in text and "Diterima server pada" in text
    # pemrosesan ulang: tepat pengukuran sejak titik data terlambat tertua yang dihitung ulang
    assert summary["reanalyzed"] == summary["expected_reanalyzed"]
    assert 3 <= len(summary["reanalyzed"]) < summary["total"]
    assert "Jumlah hasil = jumlah pengukuran: ya" in text
    assert summary["ice_status"] == "AMAN"
    # kredensial perangkat tidak pernah dicetak
    with SessionLocal() as s:
        assert s.scalars(select(AuditLog).where(AuditLog.action == "device_registered")).first()
    assert not re.search(r"[A-Za-z0-9_-]{40,}", text)     # tidak ada token panjang di keluaran
