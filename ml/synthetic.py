"""Pembangkit dataset SINTETIS untuk menguji pipeline. Bukan data nyata.

Label `ANOMALI` diberikan pada pengukuran di dalam episode kejadian yang disisipkan
(suhu naik bertahap lalu pulih), bukan dari ambang suhu. Bentuk episode adalah asumsi kita
sendiri, sehingga metrik dari dataset ini tidak boleh dikutip sebagai kinerja model.
"""
import argparse
import csv
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

from ml.data import COLUMNS

SETPOINTS = (-18.0, -2.0, 2.0, 4.0)


def generate_shipment(rng: random.Random, index: int, readings: int, start: datetime):
    setpoint = SETPOINTS[index % len(SETPOINTS)]
    labels = ["NORMAL"] * readings
    temps = [0.0] * readings
    # episode: suhu naik `peak` derajat dalam `length` pengukuran lalu turun lagi
    pos = rng.randint(30, 80)
    episodes = []
    while pos < readings - 60:
        length = rng.randint(8, 24)
        episodes.append((pos, length, rng.uniform(4.0, 10.0)))
        pos += length + rng.randint(100, 260)
    bump = [0.0] * readings
    for s, length, peak in episodes:
        for k in range(length):
            half = length / 2
            bump[s + k] = peak * (1 - abs(k - half) / half)
            labels[s + k] = "ANOMALI"
    t = start
    rows = []
    for i in range(readings):
        temps[i] = setpoint + bump[i] + rng.gauss(0, 0.3)
        # interval 5 menit dengan jitter; sesekali jeda panjang (offline)
        step = rng.choice((4, 5, 5, 5, 6)) if rng.random() > 0.01 else rng.randint(30, 120)
        t += timedelta(minutes=step)
        rows.append((t, round(temps[i], 2), labels[i]))
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", required=True)
    ap.add_argument("--shipments", type=int, default=6)
    ap.add_argument("--readings", type=int, default=1500)
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()
    if not Path(args.out).name.startswith("synthetic_"):
        raise SystemExit("Nama berkas dataset sintetis harus berawalan 'synthetic_'.")
    rng = random.Random(args.seed)
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(COLUMNS)
        for n in range(args.shipments):
            for ts, temp, label in generate_shipment(rng, n, args.readings, start):
                w.writerow(["SYN-%03d" % n, "SYN-SHP-%03d" % n, ts.isoformat(), temp, label])
    print("Dataset sintetis ditulis ke %s (seed %d)." % (args.out, args.seed))


if __name__ == "__main__":
    main()
