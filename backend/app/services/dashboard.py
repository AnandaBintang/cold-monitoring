"""M6: ringkasan dashboard untuk pengiriman aktif (FR-31, FR-36). Hanya membaca."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Measurement, Shipment
from app.services import detection


def summary(session: Session) -> dict:
    shipments = list(session.scalars(
        select(Shipment).where(Shipment.status == "AKTIF")
        .order_by(Shipment.created_at.desc(), Shipment.shipment_id.desc())))
    ids = [s.shipment_id for s in shipments]
    if not ids:
        return {"active_shipments": 0, "anomaly_total": 0, "shipments": []}

    # "Terkini" = measured_at terbesar, bukan baris yang terakhir diterima. Satu kueri
    # berindeks (shipment_id, measured_at) per pengiriman aktif; jumlahnya kecil.
    last_rows = {}
    for sid in ids:
        m = session.scalar(
            select(Measurement).where(Measurement.shipment_id == sid)
            .order_by(Measurement.measured_at.desc(), Measurement.id.desc()).limit(1))
        if m is not None:
            last_rows[sid] = m
    # hasil deteksi hanya untuk pengukuran terkini dan untuk hitungan anomali
    last_ids = [m.id for m in last_rows.values()]
    lr_last = {r.measurement_id: r for r in session.execute(
        select(detection.latest_results(last_ids).subquery()))} if last_ids else {}

    all_ids = select(Measurement.id).where(Measurement.shipment_id.in_(ids))
    lr = detection.latest_results(all_ids).subquery()
    counts = dict(session.execute(
        select(Measurement.shipment_id, func.count())
        .join(lr, lr.c.measurement_id == Measurement.id)
        .where(lr.c.label == "ANOMALI").group_by(Measurement.shipment_id)).all())

    cards = []
    for s in shipments:
        m = last_rows.get(s.shipment_id)
        last = None
        if m is not None:
            r = lr_last.get(m.id)
            last = {
                "measured_at": m.measured_at, "received_at": m.received_at,
                "delay_seconds": (m.received_at - m.measured_at).total_seconds(),
                "temperature": float(m.temperature_c),
                "humidity": None if m.humidity_pct is None else float(m.humidity_pct),
                "device_id": m.device_id,
                "detection": detection.detection_payload(
                    r.label if r else None, r.model_version if r else None,
                    r.analyzed_at if r else None),
            }
        cards.append({"shipment_id": s.shipment_id, "commodity_type": s.commodity_type,
                      "origin": s.origin, "destination": s.destination,
                      "last_measurement": last, "anomaly_count": counts.get(s.shipment_id, 0)})
    return {"active_shipments": len(cards), "anomaly_total": sum(counts.values()), "shipments": cards}
