"""M6 dan M7: riwayat pengukuran, log anomali, dan traceability (FR-32 sampai FR-39).

Semua urutan memakai `measured_at` (lalu `id` sebagai pemutus seri), bukan urutan kedatangan.
Layanan ini hanya membaca dan tidak melakukan commit.
"""
import base64
from datetime import datetime, timezone

from sqlalchemy import func, select, tuple_
from sqlalchemy.orm import Session

from app.models import Measurement, Shipment, ShipmentDevice
from app.services import detection
from app.services.shipments import ShipmentNotFound


class InvalidCursor(Exception):
    pass


def encode_cursor(m: Measurement) -> str:
    raw = "%s|%d" % (m.measured_at.astimezone(timezone.utc).isoformat(), m.id)
    return base64.urlsafe_b64encode(raw.encode()).decode().rstrip("=")


def decode_cursor(cursor: str) -> tuple[datetime, int]:
    try:
        raw = base64.urlsafe_b64decode(cursor + "=" * (-len(cursor) % 4)).decode()
        ts, _, ident = raw.rpartition("|")
        when = datetime.fromisoformat(ts)
        if when.tzinfo is None:
            raise ValueError
        return when, int(ident)
    except Exception:
        raise InvalidCursor()


def require_shipment(session: Session, shipment_id: str) -> Shipment:
    shipment = session.get(Shipment, shipment_id)
    if shipment is None:
        raise ShipmentNotFound()
    return shipment


def _coordinates(m: Measurement) -> tuple[float | None, float | None]:
    """Koordinat hanya dikembalikan bila lengkap (keduanya ada) dan dalam rentang valid."""
    if m.latitude is None or m.longitude is None:
        return None, None
    lat, lon = float(m.latitude), float(m.longitude)
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None, None
    return lat, lon


def measurement_item(m: Measurement, label, version, analyzed_at) -> dict:
    f = lambda v: None if v is None else float(v)  # noqa: E731
    lat, lon = _coordinates(m)
    return {
        "measurement_id": m.id, "event_id": m.event_id, "device_id": m.device_id,
        "measured_at": m.measured_at, "received_at": m.received_at,
        "delay_seconds": (m.received_at - m.measured_at).total_seconds(),
        "time_flag": m.time_flag, "temperature": float(m.temperature_c),
        "humidity": f(m.humidity_pct), "vibration": f(m.vibration), "light_lux": f(m.light_lux),
        "latitude": lat, "longitude": lon,
        "detection": detection.detection_payload(label, version, analyzed_at),
    }


def _attach_results(session: Session, rows: list[Measurement]) -> list[dict]:
    sub = detection.latest_results([m.id for m in rows]).subquery()
    found = {r.measurement_id: r for r in session.execute(select(sub))} if rows else {}
    out = []
    for m in rows:
        r = found.get(m.id)
        out.append(measurement_item(m, r.label if r else None, r.model_version if r else None,
                                    r.analyzed_at if r else None))
    return out


def list_measurements(session: Session, shipment_id: str, *, start: datetime | None = None,
                      end: datetime | None = None, limit: int = 100, cursor: str | None = None,
                      anomalies_only: bool = False) -> tuple[list[dict], str | None]:
    """Satu halaman menurut `measured_at` menaik. `next_cursor` kosong pada halaman terakhir."""
    require_shipment(session, shipment_id)
    conds = [Measurement.shipment_id == shipment_id]
    if start is not None:
        conds.append(Measurement.measured_at >= start)
    if end is not None:
        conds.append(Measurement.measured_at <= end)
    if cursor:
        ts, ident = decode_cursor(cursor)
        conds.append(tuple_(Measurement.measured_at, Measurement.id) > tuple_(ts, ident))
    order = (Measurement.measured_at, Measurement.id)

    if anomalies_only:
        ids = select(Measurement.id).where(Measurement.shipment_id == shipment_id)
        lr = detection.latest_results(ids).subquery()
        found = session.execute(
            select(Measurement, lr.c.label, lr.c.model_version, lr.c.analyzed_at)
            .join(lr, lr.c.measurement_id == Measurement.id)
            .where(*conds, lr.c.label == "ANOMALI").order_by(*order).limit(limit + 1)).all()
        page = found[:limit]
        items = [measurement_item(m, lbl, ver, at) for m, lbl, ver, at in page]
        last = page[-1][0] if page else None
        more = len(found) > limit
    else:
        found = list(session.scalars(
            select(Measurement).where(*conds).order_by(*order).limit(limit + 1)))
        page = found[:limit]
        items = _attach_results(session, page)
        last = page[-1] if page else None
        more = len(found) > limit
    return items, (encode_cursor(last) if more and last is not None else None)


def iter_measurement_chunks(session: Session, shipment_id: str, chunk_size: int = 2000):
    """Hasilkan seluruh pengukuran satu pengiriman, urut `measured_at` lalu `id`, per potongan.

    Memori dan ukuran daftar `IN` dibatasi `chunk_size`, tidak tumbuh bersama data. Transaksi diakhiri
    sebelum tiap potongan diserahkan, sehingga koneksi tidak ditahan selama pembaca (mungkin lambat)
    mengambilnya. Konsekuensinya bukan snapshot tunggal: pengukuran yang tiba selama penelusuran bisa
    ikut atau tidak, sama seperti paginasi kursor di `list_measurements`.
    """
    after = None
    while True:
        conds = [Measurement.shipment_id == shipment_id]
        if after is not None:
            conds.append(tuple_(Measurement.measured_at, Measurement.id) > tuple_(*after))
        rows = list(session.scalars(select(Measurement).where(*conds)
                                    .order_by(Measurement.measured_at, Measurement.id).limit(chunk_size)))
        if not rows:
            return
        items = _attach_results(session, rows)
        after = (rows[-1].measured_at, rows[-1].id)
        full = len(rows) == chunk_size
        session.rollback()          # lepaskan koneksi sebelum yield (baca saja, tidak ada yang hilang)
        yield items
        if not full:
            return


def attachments(session: Session, shipment_id: str) -> list[ShipmentDevice]:
    return list(session.scalars(
        select(ShipmentDevice).where(ShipmentDevice.shipment_id == shipment_id)
        .order_by(ShipmentDevice.attached_at, ShipmentDevice.device_id)))


def traceability(session: Session, shipment_id: str) -> dict:
    """Riwayat lengkap satu pengiriman, juga setelah `SELESAI`."""
    shipment = require_shipment(session, shipment_id)
    devices = list(session.scalars(
        select(ShipmentDevice).where(ShipmentDevice.shipment_id == shipment_id)
        .order_by(ShipmentDevice.attached_at, ShipmentDevice.device_id)))
    rows = list(session.scalars(
        select(Measurement).where(Measurement.shipment_id == shipment_id)
        .order_by(Measurement.measured_at, Measurement.id)))
    items = _attach_results(session, rows)
    analyzed = sum(1 for i in items if i["detection"]["label"] is not None)
    summary = {
        "total_measurements": len(items), "analyzed": analyzed,
        "not_analyzed": len(items) - analyzed,
        "anomalies": sum(1 for i in items if i["detection"]["label"] == "Anomali"),
        "first_measured_at": rows[0].measured_at if rows else None,
        "last_measured_at": rows[-1].measured_at if rows else None,
    }
    return {"shipment": shipment, "devices": devices, "summary": summary, "measurements": items}
