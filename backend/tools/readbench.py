"""Ukur kecepatan baca API pada data besar (pelengkap T-70).

Jalankan setelah `tools.loadtest` mengisi database uji. Login memakai akun Administrator yang
kata sandinya diberikan lewat environment ADMIN_PASSWORD (tidak lewat argumen). Hanya membaca.

Pemakaian: ADMIN_PASSWORD=... python -m tools.readbench --url http://127.0.0.1:8000 --repeat 5
"""
import argparse
import os
import statistics
import time

import httpx


def timed(client: httpx.Client, path: str, params: dict | None = None) -> tuple[float, httpx.Response]:
    t0 = time.perf_counter()
    r = client.get(path, params=params)
    r.content   # pastikan seluruh isi terbaca
    return time.perf_counter() - t0, r


def measure(client, label, path, params=None, repeat=5, note=lambda r: ""):
    times, last = [], None
    for _ in range(repeat):
        elapsed, last = timed(client, path, params)
        if last.status_code != 200:
            print("%-52s HTTP %d" % (label, last.status_code))
            return
        times.append(elapsed)
    print("%-52s median %.3f dtk, maks %.3f dtk  %s" % (
        label, statistics.median(times), max(times), note(last)))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://127.0.0.1:8000")
    ap.add_argument("--username", default="admin")
    ap.add_argument("--repeat", type=int, default=5)
    ap.add_argument("--prefix", default="LT-")
    args = ap.parse_args()
    password = os.environ.get("ADMIN_PASSWORD")
    if not password:
        raise SystemExit("Set ADMIN_PASSWORD.")

    with httpx.Client(base_url=args.url, timeout=300) as client:
        login = client.post("/api/v1/auth/login", json={"username": args.username, "password": password})
        login.raise_for_status()
        client.headers["Authorization"] = "Bearer " + login.json()["access_token"]

        shipments = [s for s in client.get("/api/v1/shipments").json() if s["shipment_id"].startswith(args.prefix)]
        if not shipments:
            raise SystemExit("Tidak ada pengiriman berawalan %s; jalankan tools.loadtest dulu." % args.prefix)
        sid = shipments[0]["shipment_id"]
        base = "/api/v1/shipments/" + sid
        print("Pengiriman uji: %d, contoh %s. Tiap baris diulang %d kali.\n" % (len(shipments), sid, args.repeat))

        r = args.repeat
        measure(client, "GET /shipments (%d pengiriman)" % len(shipments), "/api/v1/shipments", repeat=r)
        measure(client, "GET /dashboard/summary", "/api/v1/dashboard/summary", repeat=r,
                note=lambda x: "(%d pengiriman aktif)" % x.json()["active_shipments"])
        measure(client, "GET measurements limit=100", base + "/measurements", {"limit": 100}, r)
        measure(client, "GET measurements limit=500", base + "/measurements", {"limit": 500}, r)

        # Halaman dalam: ikuti kursor puluhan kali, ukur halaman terakhir yang dicapai.
        cursor, pages = None, 0
        while pages < 80:
            _, resp = timed(client, base + "/measurements", {"limit": 500, **({"cursor": cursor} if cursor else {})})
            cursor = resp.json()["next_cursor"]
            pages += 1
            if not cursor:
                break
        if cursor:
            measure(client, "GET measurements limit=500 di halaman ke-%d" % (pages + 1), base + "/measurements",
                    {"limit": 500, "cursor": cursor}, r)

        measure(client, "GET anomalies limit=500", base + "/anomalies", {"limit": 500}, r)
        measure(client, "GET traceability (seluruh data)", base + "/traceability", repeat=max(1, r // 2),
                note=lambda x: "(%.1f MB, %d pengukuran)" % (len(x.content) / 1e6, len(x.json()["measurements"])))
        measure(client, "GET report CSV (seluruh data)", base + "/report", repeat=max(1, r // 2),
                note=lambda x: "(%.1f MB, %d baris)" % (len(x.content) / 1e6, x.text.count("\n") - 1))


if __name__ == "__main__":
    main()
