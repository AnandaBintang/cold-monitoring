"""Uji beban sederhana untuk penerimaan data (T-70; NFR-01, NFR-03, NFR-04).

PERINGATAN: alat ini membuat perangkat, pengiriman, dan puluhan ribu pengukuran. Jalankan hanya
terhadap database uji yang bisa dibuang, bukan produksi. Data dibuat dengan awalan `LT-`.

Skenario: N perangkat (satu pengiriman tiap perangkat) masing-masing mengirim batch berisi `--batch`
item selama `--duration` detik. `--interval 0` berarti kirim segera setelah respons sebelumnya
(tekanan maksimum); nilai lebih besar meniru perangkat yang mengirim berkala.

Hasil yang dilaporkan hanyalah yang diukur: latensi per permintaan, throughput, kode status, dan
kecocokan jumlah baris di database dengan jumlah item yang dikonfirmasi `accepted`. Dengan
`--wait-detection` juga diukur berapa lama sampai semua pengukuran punya hasil deteksi
(worker harus sedang berjalan).

Pemakaian: python -m tools.loadtest --url http://127.0.0.1:8000 --devices 10 --duration 30
"""
import argparse
import statistics
import threading
import time
from datetime import datetime, timedelta, timezone

import httpx
from sqlalchemy import func, select

from app.db import SessionLocal
from app.models import Device, Measurement, Shipment, ShipmentDevice, User
from app.models import DetectionResult
from app.security import hash_credential, new_device_credential


def setup(devices: int, run_id: str) -> list[dict]:
    """Buat perangkat dan pengiriman uji langsung di database; kembalikan kredensialnya."""
    out = []
    with SessionLocal() as s:
        admin = s.scalar(select(User).where(User.role == "ADMINISTRATOR"))
        if admin is None:
            raise SystemExit("Belum ada Administrator. Jalankan tools.create_admin atau tools.seed dulu.")
        for i in range(devices):
            device_id, shipment_id = "LT-%s-%02d" % (run_id, i), "LT-%s-%02d" % (run_id, i)
            credential = new_device_credential()
            s.add(Shipment(shipment_id=shipment_id, commodity_type="Uji beban", created_by=admin.id))
            s.add(Device(device_id=device_id, credential_hash=hash_credential(credential)))
            s.flush()
            s.add(ShipmentDevice(shipment_id=shipment_id, device_id=device_id,
                                 attached_at=datetime.now(timezone.utc) - timedelta(days=3)))
            out.append({"device_id": device_id, "shipment_id": shipment_id, "key": credential})
        s.commit()
    return out


def percentile(values: list[float], p: float) -> float:
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(round(p / 100 * (len(ordered) - 1))))]


def worker_loop(url: str, dev: dict, batch: int, duration: float, interval: float, out: dict) -> None:
    """Satu perangkat: kirim batch berurutan sampai waktu habis. Setiap event_id unik."""
    latencies, statuses, accepted, sent = [], {}, 0, 0
    counter = 0
    deadline = time.monotonic() + duration
    base = datetime.now(timezone.utc) - timedelta(hours=2)
    with httpx.Client(timeout=60, headers={"X-Device-Key": dev["key"]}) as client:
        while time.monotonic() < deadline:
            items = []
            for _ in range(batch):
                counter += 1
                items.append({"event_id": "E-%07d" % counter,
                              "measured_at": (base + timedelta(seconds=counter * 30)).isoformat(),
                              "temperature": round(2.0 + (counter % 17) * 0.1, 2), "humidity": 75.0})
            started = time.perf_counter()
            try:
                r = client.post(url + "/api/v1/measurements", json={
                    "device_id": dev["device_id"], "shipment_id": dev["shipment_id"], "measurements": items})
                elapsed = time.perf_counter() - started
                statuses[r.status_code] = statuses.get(r.status_code, 0) + 1
                if r.status_code == 200:
                    latencies.append(elapsed)
                    accepted += len(r.json()["accepted"])
                sent += len(items)
            except httpx.HTTPError as e:
                statuses[type(e).__name__] = statuses.get(type(e).__name__, 0) + 1
            if interval > 0:
                time.sleep(interval)
    out[dev["device_id"]] = {"lat": latencies, "status": statuses, "accepted": accepted, "sent": sent}


def run(url: str, devices: list[dict], batch: int, duration: float, interval: float) -> dict:
    results: dict = {}
    threads = [threading.Thread(target=worker_loop, args=(url, d, batch, duration, interval, results))
               for d in devices]
    t0 = time.perf_counter()
    [t.start() for t in threads]
    [t.join() for t in threads]
    wall = time.perf_counter() - t0
    lat = [x for r in results.values() for x in r["lat"]]
    status: dict = {}
    for r in results.values():
        for k, v in r["status"].items():
            status[k] = status.get(k, 0) + v
    return {"wall": wall, "lat": lat, "status": status,
            "accepted": sum(r["accepted"] for r in results.values()),
            "sent": sum(r["sent"] for r in results.values())}


def report(title: str, r: dict, batch: int) -> None:
    lat = r["lat"]
    print("\n== %s" % title)
    print("durasi nyata        : %.1f dtk" % r["wall"])
    print("permintaan berhasil : %d (kode status: %s)" % (len(lat), r["status"]))
    if lat:
        print("latensi per batch %d item (detik): rata-rata %.3f, median %.3f, p95 %.3f, p99 %.3f, maks %.3f" % (
            batch, statistics.mean(lat), statistics.median(lat), percentile(lat, 95),
            percentile(lat, 99), max(lat)))
    print("item dikonfirmasi   : %d dari %d terkirim (%.0f item/dtk)" % (
        r["accepted"], r["sent"], r["accepted"] / r["wall"]))


def db_count(devices: list[dict]) -> tuple[int, int]:
    ids = [d["shipment_id"] for d in devices]
    with SessionLocal() as s:
        m = s.scalar(select(func.count()).select_from(Measurement).where(Measurement.shipment_id.in_(ids)))
        a = s.scalar(select(func.count()).select_from(DetectionResult).join(
            Measurement, Measurement.id == DetectionResult.measurement_id).where(Measurement.shipment_id.in_(ids)))
    return m, a


def wait_detection(devices: list[dict], total: int, timeout: float) -> None:
    t0 = time.perf_counter()
    while True:
        _, analysed = db_count(devices)
        if analysed >= total:
            print("deteksi selesai     : %d hasil dalam %.1f dtk setelah beban berhenti" % (analysed, time.perf_counter() - t0))
            return
        if time.perf_counter() - t0 > timeout:
            print("deteksi BELUM selesai setelah %.0f dtk: %d dari %d pengukuran dianalisis" % (timeout, analysed, total))
            return
        time.sleep(1)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://127.0.0.1:8000")
    ap.add_argument("--devices", type=int, default=10)
    ap.add_argument("--batch", type=int, default=100)
    ap.add_argument("--duration", type=float, default=30)
    ap.add_argument("--interval", type=float, default=0, help="jeda antar batch per perangkat (detik)")
    ap.add_argument("--wait-detection", type=float, default=0, metavar="DETIK",
                    help="tunggu sampai semua pengukuran dianalisis, maksimal sekian detik")
    args = ap.parse_args()

    run_id = datetime.now().strftime("%H%M%S")
    devs = setup(args.devices, run_id)
    print("Dibuat %d perangkat uji (awalan LT-%s)." % (len(devs), run_id))
    r = run(args.url, devs, args.batch, args.duration, args.interval)
    report("%d perangkat serentak, batch %d item, jeda %.1f dtk" % (args.devices, args.batch, args.interval),
           r, args.batch)
    stored, _ = db_count(devs)
    ok = "COCOK" if stored == r["accepted"] else "TIDAK COCOK"
    print("baris di database   : %d (item dikonfirmasi %d): %s" % (stored, r["accepted"], ok))
    if args.wait_detection:
        wait_detection(devs, stored, args.wait_detection)


if __name__ == "__main__":
    main()
