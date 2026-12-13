"""Klien perangkat referensi (persiapan T-72): antrean lokal tahan mati listrik dan sinkronisasi aman.

Ini contoh bagi tim perangkat keras, bukan firmware. Aturan yang dicontohkan (lihat
`docs/DEVICE_CONTRACT.md`):

1. Setiap pembacaan masuk antrean lokal (SQLite) dulu, dengan `event_id` tetap yang dibuat sekali.
2. Kirim paling banyak `batch_size` (maks 100) pembacaan tertua per permintaan.
3. Hapus dari antrean HANYA item yang tercantum di `accepted` atau `duplicates`.
4. Gagal apa pun selain 200 (503, 5xx, jaringan putus, batas waktu, respons terpotong): jangan hapus
   apa pun, tunggu dengan jeda yang makin panjang, lalu kirim ulang seluruh batch yang sama. Aman karena
   `event_id` yang sama hanya menjadi `duplicates`.
5. `rejected`: item cacat, jangan dikirim ulang apa adanya; simpan alasan untuk diperiksa.
6. 401, 403, dan 422 bukan masalah sementara: berhenti, data tetap utuh di antrean.
7. 413: kecilkan batch lalu coba lagi.

Pemakaian (contoh, mengisi 250 pembacaan lalu mengirim):
    python -m tools.device_client --url http://127.0.0.1:8000 --device IOT-001 \\
        --shipment SHP-2026-001 --key <kredensial> --db antrean.sqlite --simulate 250
"""
import argparse
import json
import random
import sqlite3
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Callable

MAX_BATCH = 100


@dataclass
class SyncReport:
    sent_requests: int = 0
    synced: int = 0              # dihapus dari antrean karena accepted atau duplicates
    rejected: list = field(default_factory=list)   # (event_id, reason)
    retries: int = 0
    halted: str | None = None    # alasan berhenti permanen, mis. "401"
    pending: int = 0             # sisa di antrean


class DeviceQueue:
    """Antrean tahan restart. `event_id` dibuat dari nomor urut yang tersimpan, jadi tidak berulang."""

    def __init__(self, path: str, device_id: str):
        self.device_id = device_id
        self.db = sqlite3.connect(path)
        self.db.execute("CREATE TABLE IF NOT EXISTS queue (seq INTEGER PRIMARY KEY AUTOINCREMENT, payload TEXT NOT NULL)")
        self.db.execute("CREATE TABLE IF NOT EXISTS rejected (event_id TEXT, reason TEXT, payload TEXT)")
        self.db.commit()

    def add(self, measured_at: datetime, temperature: float, **extra) -> str:
        """Simpan satu pembacaan. `measured_at` harus punya zona waktu (disimpan sebagai ISO 8601)."""
        if measured_at.tzinfo is None:
            raise ValueError("measured_at harus punya zona waktu")
        cur = self.db.execute("INSERT INTO queue (payload) VALUES ('')")
        event_id = "%s-%010d" % (self.device_id, cur.lastrowid)
        payload = {"event_id": event_id, "measured_at": measured_at.isoformat(), "temperature": temperature, **extra}
        self.db.execute("UPDATE queue SET payload = ? WHERE seq = ?", (json.dumps(payload), cur.lastrowid))
        self.db.commit()
        return event_id

    def add_raw(self, payload: dict) -> None:
        """Untuk uji: masukkan payload apa adanya (mis. item cacat)."""
        self.db.execute("INSERT INTO queue (payload) VALUES (?)", (json.dumps(payload),))
        self.db.commit()

    def head(self, n: int) -> list[dict]:
        rows = self.db.execute("SELECT payload FROM queue ORDER BY seq LIMIT ?", (n,)).fetchall()
        return [json.loads(r[0]) for r in rows]

    def remove(self, event_ids: set[str]) -> None:
        for e in event_ids:
            self.db.execute("DELETE FROM queue WHERE json_extract(payload, '$.event_id') = ?", (e,))
        self.db.commit()

    def reject(self, item: dict, reason: str) -> None:
        self.db.execute("INSERT INTO rejected VALUES (?, ?, ?)", (item.get("event_id"), reason, json.dumps(item)))
        self.remove({item["event_id"]})

    def count(self) -> int:
        return self.db.execute("SELECT COUNT(*) FROM queue").fetchone()[0]

    def rejected(self) -> list[tuple]:
        return self.db.execute("SELECT event_id, reason FROM rejected").fetchall()


class DeviceClient:
    def __init__(self, http, queue: DeviceQueue, *, base_url: str, device_id: str, shipment_id: str, key: str,
                 batch_size: int = MAX_BATCH, sleep: Callable[[float], None] = time.sleep,
                 rng: random.Random | None = None, max_backoff: float = 300.0):
        self.http, self.queue = http, queue
        self.base_url, self.device_id, self.shipment_id, self.key = base_url, device_id, shipment_id, key
        self.batch_size = min(batch_size, MAX_BATCH)
        self.sleep, self.rng, self.max_backoff = sleep, rng or random.Random(), max_backoff
        self.backoff_log: list[float] = []

    def _wait(self, attempt: int) -> None:
        """Jeda eksponensial dengan jitter, agar banyak perangkat tidak mengetuk server serentak."""
        delay = min(self.max_backoff, 2.0 ** attempt) * (0.5 + self.rng.random() / 2)
        self.backoff_log.append(delay)
        self.sleep(delay)

    def sync(self, max_attempts: int = 8) -> SyncReport:
        """Kirim sampai antrean kosong, atau berhenti karena kegagalan permanen / percobaan habis."""
        report = SyncReport()
        failures = 0
        while self.queue.count() > 0:
            batch = self.queue.head(self.batch_size)
            report.sent_requests += 1
            try:
                resp = self.http.post(
                    self.base_url + "/api/v1/measurements", headers={"X-Device-Key": self.key}, timeout=30,
                    json={"device_id": self.device_id, "shipment_id": self.shipment_id, "measurements": batch})
                status = resp.status_code
            except Exception:           # jaringan putus, batas waktu, respons terpotong: hasilnya tidak diketahui
                status, resp = None, None

            if status == 200:
                body = self._parse(resp)
                if body is None:        # 200 tetapi isi tidak terbaca: anggap tidak diakui
                    status = None
                else:
                    self._apply(batch, body, report)
                    failures = 0
                    continue
            if status in (401, 403, 422):
                report.halted = str(status)   # bukan masalah sementara; data tetap aman di antrean
                break
            if status == 413 and self.batch_size > 1:
                self.batch_size = max(1, self.batch_size // 2)
                continue
            # 503, 5xx lain, 429, jaringan putus, dan sebagainya: kirim ulang seluruh batch yang sama
            failures += 1
            report.retries += 1
            if failures >= max_attempts:
                report.halted = "percobaan habis"
                break
            self._wait(failures)
        report.pending = self.queue.count()
        return report

    @staticmethod
    def _parse(resp) -> dict | None:
        try:
            body = resp.json()
            if all(isinstance(body.get(k), list) for k in ("accepted", "duplicates", "rejected")):
                return body
        except Exception:
            pass
        return None

    def _apply(self, batch: list[dict], body: dict, report: SyncReport) -> None:
        done = set(body["accepted"]) | set(body["duplicates"])
        sent_ids = {i["event_id"] for i in batch}
        self.queue.remove(done & sent_ids)          # hanya yang memang kita kirim dan diakui
        report.synced += len(done & sent_ids)
        by_id = {i["event_id"]: i for i in batch}
        for r in body["rejected"]:
            item = by_id.get(r.get("event_id"))
            if item is not None:
                self.queue.reject(item, r.get("reason", "tidak diketahui"))
                report.rejected.append((item["event_id"], r.get("reason")))
        # Item yang tidak tercantum di accepted, duplicates, maupun rejected tetap di antrean.


def main() -> None:
    import httpx
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--url", default="http://127.0.0.1:8000")
    ap.add_argument("--device", required=True)
    ap.add_argument("--shipment", required=True)
    ap.add_argument("--key", required=True)
    ap.add_argument("--db", default="antrean.sqlite")
    ap.add_argument("--simulate", type=int, default=0, help="isi antrean dengan N pembacaan sebelum mengirim")
    args = ap.parse_args()
    queue = DeviceQueue(args.db, args.device)
    now = datetime.now(timezone.utc)
    rnd = random.Random(1)
    for i in range(args.simulate):
        queue.add(now - timedelta(minutes=args.simulate - i), round(rnd.uniform(1.0, 5.0), 2), humidity=75.0)
    with httpx.Client() as http:
        report = DeviceClient(http, queue, base_url=args.url, device_id=args.device,
                              shipment_id=args.shipment, key=args.key).sync()
    print("permintaan: %d, tersinkron: %d, ditolak: %d, percobaan ulang: %d, sisa antrean: %d%s" % (
        report.sent_requests, report.synced, len(report.rejected), report.retries, report.pending,
        ", BERHENTI: " + report.halted if report.halted else ""))
    for event_id, reason in report.rejected:
        print("  ditolak %s: %s" % (event_id, reason))


if __name__ == "__main__":
    main()
