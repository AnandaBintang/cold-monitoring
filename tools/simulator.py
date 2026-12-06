"""Simulator perangkat: meniru antrean lokal setelah offline lalu mengirim batch.

Skenario: N pengukuran tersebar beberapa jam ke belakang, dikirim dalam urutan acak,
dipecah menjadi batch, dengan satu batch dikirim ulang (retry) dan beberapa item cacat.
"""
import argparse
import random
from datetime import datetime, timedelta, timezone

import httpx


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:8000")
    ap.add_argument("--device", required=True)
    ap.add_argument("--shipment", required=True)
    ap.add_argument("--key", required=True)
    ap.add_argument("--count", type=int, default=250)
    ap.add_argument("--batch", type=int, default=100)
    ap.add_argument("--seed", type=int, default=1)
    args = ap.parse_args()

    rnd = random.Random(args.seed)
    now = datetime.now(timezone.utc)
    queue = [{
        "event_id": "SIM-%05d" % i,
        "measured_at": (now - timedelta(minutes=args.count - i)).isoformat(),
        "temperature": round(rnd.uniform(1.0, 5.0), 2),
        "humidity": round(rnd.uniform(70, 85), 1),
    } for i in range(args.count)]
    rnd.shuffle(queue)
    queue[3]["temperature"] = "error"                 # item cacat
    queue[7]["measured_at"] = "2026-01-01T00:00:00"   # tanpa zona waktu

    batches = [queue[i:i + args.batch] for i in range(0, len(queue), args.batch)]
    sends = batches + [batches[0]]                    # retry batch pertama
    headers = {"X-Device-Key": args.key}
    with httpx.Client(timeout=30) as client:
        for n, batch in enumerate(sends, 1):
            r = client.post(args.url + "/api/v1/measurements", headers=headers, json={
                "device_id": args.device, "shipment_id": args.shipment, "measurements": batch})
            body = r.json()
            if r.status_code == 200:
                print("kirim %d: %d item -> diterima %d, duplikat %d, ditolak %d" % (
                    n, len(batch), len(body["accepted"]), len(body["duplicates"]), len(body["rejected"])))
            else:
                print("kirim %d: HTTP %d %s" % (n, r.status_code, body))


if __name__ == "__main__":
    main()
