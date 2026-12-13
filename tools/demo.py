"""Skenario demo end to end lewat API (T-73).

Alur: daftarkan perangkat dan pengiriman, kirim data yang menumpuk saat offline (diukur
berjam-jam lalu, diterima sekarang), jalankan worker, kirim data terlambat yang menyela,
jalankan worker lagi lalu tunjukkan pemrosesan ulang, dashboard, dan kalkulator es.

Pemakaian (API berjalan, model tersedia di MODEL_PATH; lihat docs/DEMO.md):
    python -m tools.demo --admin-password <kata sandi admin>

Label berasal dari model yang Anda sediakan. Dengan model sintetis, hasilnya hanya
memperagakan alur, bukan kinerja deteksi.
"""
import argparse
import random
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable

import httpx

SPIKE = range(14, 20)       # indeks pembacaan yang suhunya naik (pintu terbuka, misalnya)


def _readings(tag: str, start: datetime, count: int, step_min: int, rnd: random.Random) -> list[dict]:
    rows = []
    for i in range(count):
        bump = 0.0
        if i in SPIKE:
            k = i - SPIKE.start
            bump = 6.0 * (1 - abs(k - (len(SPIKE) - 1) / 2) / (len(SPIKE) / 2))
        rows.append({
            "event_id": "DEMO-%s-%03d" % (tag, i),
            "measured_at": (start + timedelta(minutes=step_min * i)).isoformat(),
            "temperature": round(2.0 + bump + rnd.gauss(0, 0.2), 2),
            "humidity": round(rnd.uniform(72, 80), 1),
        })
    return rows


def _fetch_all(client: httpx.Client, headers: dict, shipment_id: str) -> list[dict]:
    items, cursor = [], None
    while True:
        params = {"limit": 500, **({"cursor": cursor} if cursor else {})}
        r = client.get("/api/v1/shipments/%s/measurements" % shipment_id, headers=headers, params=params)
        r.raise_for_status()
        body = r.json()
        items += body["items"]
        cursor = body["next_cursor"]
        if not cursor:
            return items


def _label(item: dict) -> str:
    return item["detection"]["label"] or "belum dianalisis"


def _fmt_delay(seconds: float) -> str:
    return "%d jam %02d menit" % (seconds // 3600, (seconds % 3600) // 60)


def run_demo(client: httpx.Client, admin_user: str, admin_password: str,
             process: Callable[[], None], out: Callable[[str], None] = print,
             seed: int = 7) -> dict:
    """Jalankan skenario dan kembalikan ringkasan untuk diperiksa (dipakai tes)."""
    rnd = random.Random(seed)
    now = datetime.now(timezone.utc)
    tag = now.strftime("%H%M%S")

    def step(title: str) -> None:
        out("\n== %s" % title)

    step("1. Login dan siapkan perangkat serta pengiriman")
    r = client.post("/api/v1/auth/login", json={"username": admin_user, "password": admin_password})
    r.raise_for_status()
    auth = {"Authorization": "Bearer " + r.json()["access_token"]}
    device = client.post("/api/v1/devices", headers=auth,
                         json={"device_id": "DEMO-%s" % tag, "description": "Perangkat demo"})
    device.raise_for_status()
    device_id, device_key = device.json()["device_id"], device.json()["credential"]
    shipment = client.post("/api/v1/shipments", headers=auth, json={
        "commodity_type": "Tuna", "origin": "Pelabuhan Muara Baru", "destination": "Pasar Induk",
        "driver_name": "Pengemudi Demo"})
    shipment.raise_for_status()
    shipment_id = shipment.json()["shipment_id"]
    client.post("/api/v1/shipments/%s/devices" % shipment_id, headers=auth, json={
        "device_id": device_id, "attached_at": (now - timedelta(hours=8)).isoformat()}).raise_for_status()
    out("Perangkat %s dipasang pada pengiriman %s. Kredensial perangkat hanya tampil sekali dan tidak dicetak." % (
        device_id, shipment_id))

    step("2. Perangkat offline: data tertumpuk 6 jam, baru terkirim sekarang")
    start = now - timedelta(hours=6)
    backlog = _readings(tag, start, 30, 10, rnd)
    post = client.post("/api/v1/measurements", headers={"X-Device-Key": device_key}, json={
        "device_id": device_id, "shipment_id": shipment_id, "measurements": backlog})
    post.raise_for_status()
    out("Terkirim %d pengukuran; diterima %d, duplikat %d, ditolak %d." % (
        len(backlog), len(post.json()["accepted"]), len(post.json()["duplicates"]), len(post.json()["rejected"])))
    first = _fetch_all(client, auth, shipment_id)
    out("Contoh: diukur pada %s, diterima server pada %s (tertunda %s)." % (
        first[0]["measured_at"], first[0]["received_at"], _fmt_delay(first[0]["delay_seconds"])))
    out("Status analisis saat ini: %s." % ", ".join(sorted({_label(i) for i in first})))

    step("3. Worker menganalisis")
    process()
    analyzed = _fetch_all(client, auth, shipment_id)
    counts = {}
    for i in analyzed:
        counts[_label(i)] = counts.get(_label(i), 0) + 1
    out("Hasil: %s." % ", ".join("%s %d" % kv for kv in sorted(counts.items())))
    before = {i["event_id"]: i for i in analyzed}

    step("4. Data terlambat menyela (diukur di tengah, tiba belakangan)")
    late = _readings("LATE" + tag, start + timedelta(minutes=5 + 10 * 13), 3, 10, rnd)
    for row in late:
        row["temperature"] = round(rnd.uniform(5.5, 7.5), 2)
    r = client.post("/api/v1/measurements", headers={"X-Device-Key": device_key}, json={
        "device_id": device_id, "shipment_id": shipment_id, "measurements": late})
    r.raise_for_status()
    out("Terkirim %d pengukuran lama; diterima %d." % (len(late), len(r.json()["accepted"])))
    process()
    after_items = _fetch_all(client, auth, shipment_id)
    after = {i["event_id"]: i for i in after_items}
    earliest_late = min(row["measured_at"] for row in late)
    reanalyzed = [e for e, i in before.items()
                  if i["detection"]["analyzed_at"] != after[e]["detection"]["analyzed_at"]]
    relabeled = [e for e, i in before.items() if _label(i) != _label(after[e])]
    expected = [e for e, i in before.items() if i["measured_at"] >= _iso_z(earliest_late)]
    out("Urutan kronologis dijaga: %d pengukuran, data terlambat ada di posisi diukur, bukan di akhir." % len(after))
    out("Dihitung ulang sejak %s: %d pengukuran dianalisis ulang; label berubah pada %d." % (
        _iso_z(earliest_late), len(reanalyzed), len(relabeled)))
    out("Jumlah hasil = jumlah pengukuran: %s." % ("ya" if all(_label(i) != "belum dianalisis" for i in after_items) else "TIDAK"))

    step("5. Tampilan dashboard: diukur versus diterima")
    summary = client.get("/api/v1/dashboard/summary", headers=auth)
    summary.raise_for_status()
    card = next(c for c in summary.json()["shipments"] if c["shipment_id"] == shipment_id)
    last = card["last_measurement"]
    out("Pengukuran terkini (menurut waktu ukur): %.2f C" % last["temperature"])
    out("  Diukur pada            : %s" % last["measured_at"])
    out("  Diterima server pada   : %s" % last["received_at"])
    out("  Keterlambatan          : %s (bukan pembacaan real-time bila besar)" % _fmt_delay(last["delay_seconds"]))
    out("  Status                 : %s, jumlah anomali pengiriman: %d" % (_label(last), card["anomaly_count"]))

    step("6. Kalkulator es (tanpa penyimpanan)")
    ice = client.post("/api/v1/ice-calculations", headers=auth, json={
        "produk": [{"jenis": "Tuna", "berat_kg": 30}, {"jenis": "Cumi", "berat_kg": 20}],
        "suhu_awal_c": 28, "durasi_jam": 1.5, "suhu_luar_c": 30})
    ice.raise_for_status()
    body = ice.json()
    out("Tuna 30 kg + Cumi 20 kg, 28 C, 1,5 jam, luar 30 C: es %.2f kg, isi wadah %.1f%%, status %s." % (
        body["es_kg"], body["isi_pct"], body["status"]))

    return {"shipment_id": shipment_id, "device_id": device_id, "total": len(after_items),
            "backlog_delay_seconds": first[0]["delay_seconds"], "reanalyzed": sorted(reanalyzed),
            "expected_reanalyzed": sorted(expected), "relabeled": sorted(relabeled),
            "ice_status": body["status"], "last_delay_seconds": last["delay_seconds"]}


def _iso_z(value: str) -> str:
    """Samakan format ISO dengan respons API (UTC, akhiran Z)."""
    return datetime.fromisoformat(value).astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _worker_once() -> None:
    done = subprocess.run([sys.executable, "-m", "app.worker", "--once"],
                          capture_output=True, text=True)
    if done.returncode != 0:
        sys.exit("Worker gagal:\n%s" % done.stderr[-1500:])


def main() -> None:
    from app import config
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", default="http://localhost:8000")
    ap.add_argument("--admin-user", default="admin")
    ap.add_argument("--admin-password", required=True)
    args = ap.parse_args()
    if not Path(config.MODEL_PATH).exists():
        sys.exit("Model tidak ditemukan di %s. Siapkan dulu (lihat docs/DEMO.md, bagian Persiapan)." % config.MODEL_PATH)
    with httpx.Client(base_url=args.url, timeout=60) as client:
        try:
            run_demo(client, args.admin_user, args.admin_password, _worker_once)
        except httpx.HTTPStatusError as exc:
            sys.exit("Permintaan gagal: HTTP %d pada %s" % (exc.response.status_code, exc.request.url.path))
        except httpx.ConnectError:
            sys.exit("API tidak terjangkau di %s. Jalankan uvicorn dulu." % args.url)


if __name__ == "__main__":
    main()
