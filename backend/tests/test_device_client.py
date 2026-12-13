"""Klien perangkat referensi terhadap API sungguhan dengan penyuntikan kegagalan (persiapan T-72)."""
import random
from datetime import datetime, timedelta, timezone

import httpx
import pytest
from sqlalchemy import func, select

from app.db import SessionLocal
from app.models import Measurement
from tests.conftest import DEVICE, KEY, SHIPMENT
from tools.device_client import DeviceClient, DeviceQueue


class FakeResponse:
    def __init__(self, status_code, body=None):
        self.status_code, self._body = status_code, body

    def json(self):
        if self._body is None:
            raise ValueError("bukan JSON")
        return self._body


class ScriptedHttp:
    """Membungkus klien uji. Tiap panggilan mengikuti skrip; setelah skrip habis, berjalan normal.

    "ok": teruskan ke server. "503": balas 503 tanpa menyentuh server. "down": jaringan putus sebelum
    sampai server. "lost": server MEMPROSES dan COMMIT, tetapi balasan hilang (kasus paling berbahaya).
    "omit": server memproses, balasan 200 tetapi satu item dihilangkan dari daftar. "413": balas 413.
    """

    def __init__(self, real, script=()):
        self.real, self.script, self.calls = real, list(script), []

    def post(self, url, **kw):
        step = self.script.pop(0) if self.script else "ok"
        self.calls.append((step, [m["event_id"] for m in kw["json"]["measurements"]]))
        if step == "503":
            return FakeResponse(503, {"detail": "Penyimpanan gagal"})
        if step == "413":
            return FakeResponse(413, {"detail": "terlalu banyak"})
        if step == "down":
            raise httpx.ConnectError("jaringan putus")
        kw.pop("timeout", None)     # TestClient tidak menerima timeout; klien httpx asli memakainya
        resp = self.real.post(url, **kw)
        if step == "lost":
            raise httpx.ReadTimeout("balasan hilang")
        if step == "omit":
            body = resp.json()
            body["accepted"] = body["accepted"][1:]
            return FakeResponse(200, body)
        return resp


def make(client, tmp_path, script=(), n=0, **kw):
    queue = DeviceQueue(str(tmp_path / "q.sqlite"), DEVICE)
    now = datetime.now(timezone.utc)
    for i in range(n):
        queue.add(now - timedelta(minutes=n - i), 3.0 + (i % 5) * 0.1, humidity=75.0)
    http = ScriptedHttp(client, script)
    sleeps = []
    dc = DeviceClient(http, queue, base_url="", device_id=DEVICE, shipment_id=SHIPMENT, key=kw.pop("key", KEY),
                      sleep=sleeps.append, rng=random.Random(7), **kw)
    return dc, queue, http, sleeps


def stored():
    with SessionLocal() as s:
        return s.scalar(select(func.count()).select_from(Measurement))


def test_happy_path_sends_in_batches_of_100_and_empties_the_queue(client, tmp_path):
    dc, queue, http, sleeps = make(client, tmp_path, n=250)
    r = dc.sync()
    assert (r.sent_requests, r.synced, r.pending, r.halted) == (3, 250, 0, None)
    assert [len(c[1]) for c in http.calls] == [100, 100, 50] and sleeps == []
    assert stored() == 250


def test_503_keeps_everything_and_resends_the_same_whole_batch(client, tmp_path):
    dc, queue, http, sleeps = make(client, tmp_path, script=["503", "503"], n=30)
    r = dc.sync()
    assert r.synced == 30 and r.pending == 0 and r.retries == 2
    assert http.calls[0][1] == http.calls[1][1] == http.calls[2][1]       # batch yang sama, utuh
    assert len(sleeps) == 2 and sleeps[1] > sleeps[0] * 0.9              # jeda naik (jitter maks 50%)
    assert stored() == 30


def test_response_lost_after_commit_is_resolved_by_duplicates_without_double_rows(client, tmp_path):
    dc, queue, http, _ = make(client, tmp_path, script=["lost"], n=40)
    r = dc.sync()
    assert r.retries == 1 and r.synced == 40 and r.pending == 0
    assert stored() == 40                                                 # tidak ada baris ganda
    assert http.calls[0][1] == http.calls[1][1]


def test_network_down_never_drops_data(client, tmp_path):
    dc, queue, http, _ = make(client, tmp_path, script=["down"] * 3, n=10)
    r = dc.sync()
    assert r.retries == 3 and r.synced == 10 and stored() == 10


def test_gives_up_after_max_attempts_but_keeps_the_queue(client, tmp_path):
    dc, queue, http, _ = make(client, tmp_path, script=["503"] * 4, n=5)
    r = dc.sync(max_attempts=4)
    assert r.halted == "percobaan habis" and r.pending == 5 and stored() == 0
    assert dc.sync().synced == 5      # sinkronisasi berikutnya (server pulih) mengirim semuanya


def test_item_missing_from_the_response_is_not_assumed_accepted(client, tmp_path):
    dc, queue, http, _ = make(client, tmp_path, script=["omit"], n=5)
    r = dc.sync()
    # Balasan pertama menghilangkan satu item; ia tetap di antrean, dikirim lagi, lalu menjadi duplicates.
    assert r.sent_requests == 2 and r.synced == 5 and r.pending == 0
    assert len(http.calls[1][1]) == 1 and stored() == 5


def test_rejected_item_is_kept_for_inspection_and_never_resent(client, tmp_path):
    dc, queue, http, _ = make(client, tmp_path, n=3)
    queue.add_raw({"event_id": "BAD-1", "measured_at": datetime.now(timezone.utc).isoformat(), "temperature": "error"})
    r = dc.sync()
    assert r.synced == 3 and r.pending == 0 and r.rejected == [("BAD-1", "temperature_not_numeric")]
    assert queue.rejected() == [("BAD-1", "temperature_not_numeric")]
    assert r.sent_requests == 1 and stored() == 3


def test_wrong_key_halts_without_losing_or_hammering(client, tmp_path):
    dc, queue, http, sleeps = make(client, tmp_path, n=5, key="kunci-salah")
    r = dc.sync()
    assert r.halted == "401" and r.pending == 5 and r.sent_requests == 1 and sleeps == []


def test_413_halves_the_batch_and_still_delivers_everything(client, tmp_path):
    dc, queue, http, _ = make(client, tmp_path, script=["413"], n=20, batch_size=100)
    r = dc.sync()
    assert dc.batch_size == 50 and r.synced == 20 and stored() == 20


def test_queue_survives_a_restart_and_event_ids_never_repeat(client, tmp_path):
    q1 = DeviceQueue(str(tmp_path / "q.sqlite"), DEVICE)
    now = datetime.now(timezone.utc)
    first = [q1.add(now - timedelta(minutes=9 - i), 3.0) for i in range(3)]
    q1.db.close()                                                         # mati listrik
    q2 = DeviceQueue(str(tmp_path / "q.sqlite"), DEVICE)
    assert q2.count() == 3
    later = q2.add(now, 3.0)
    assert later not in first and len({*first, later}) == 4
    http = ScriptedHttp(client)
    r = DeviceClient(http, q2, base_url="", device_id=DEVICE, shipment_id=SHIPMENT, key=KEY, sleep=lambda s: None).sync()
    assert r.synced == 4 and stored() == 4


def test_naive_timestamp_is_refused_on_the_device_side():
    q = DeviceQueue(":memory:", DEVICE)
    with pytest.raises(ValueError):
        q.add(datetime(2026, 1, 1, 0, 0, 0), 3.0)
