"""M3: pengiriman (FR-04 sampai FR-06) dan pemasangan perangkat (FR-08)."""
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import Integer, cast, func, select, text, update
from sqlalchemy.orm import Session

from app.models import Shipment, ShipmentDevice, User
from app.services import audit

# Kunci penasihat untuk membangkitkan nomor urut Shipment ID. Satu kunci global cukup
# karena pembuatan pengiriman jarang; kunci dilepas otomatis saat transaksi berakhir.
_SEQ_LOCK = 7_300_001


class ShipmentNotFound(Exception):
    pass


class ShipmentClosed(Exception):
    pass


class InvalidTempRange(Exception):
    pass


def _next_id(session: Session, year: int) -> str:
    session.execute(text("SELECT pg_advisory_xact_lock(:k)"), {"k": _SEQ_LOCK})
    prefix = "SHP-%d-" % year
    last = session.scalar(
        select(func.max(cast(func.substr(Shipment.shipment_id, len(prefix) + 1), Integer)))
        .where(Shipment.shipment_id.like(prefix + "%")))
    return "%s%03d" % (prefix, (last or 0) + 1)


def _check_range(lo: Decimal | None, hi: Decimal | None) -> None:
    if lo is not None and hi is not None and lo > hi:
        raise InvalidTempRange()


def list_shipments(session: Session, status: str | None = None) -> list[Shipment]:
    stmt = select(Shipment).order_by(Shipment.created_at.desc(), Shipment.shipment_id.desc())
    if status:
        stmt = stmt.where(Shipment.status == status)
    return list(session.scalars(stmt))


def create_shipment(session: Session, actor: User, **fields) -> Shipment:
    _check_range(fields.get("temp_min_c"), fields.get("temp_max_c"))
    try:
        shipment = Shipment(
            shipment_id=_next_id(session, datetime.now(timezone.utc).year),
            created_by=actor.id, **fields)
        session.add(shipment)
        session.flush()
        audit.record(session, "USER", "shipment_created", "shipment", shipment.shipment_id,
                     user_id=actor.id)
        session.commit()
        return shipment
    except Exception:
        session.rollback()
        raise


def _locked(session: Session, shipment_id: str) -> Shipment:
    shipment = session.scalar(
        select(Shipment).where(Shipment.shipment_id == shipment_id).with_for_update())
    if shipment is None:
        raise ShipmentNotFound()
    return shipment


def update_shipment(session: Session, actor: User, shipment_id: str, **fields) -> Shipment:
    try:
        shipment = _locked(session, shipment_id)
        if shipment.status == "SELESAI":
            raise ShipmentClosed()
        lo = fields.get("temp_min_c", shipment.temp_min_c)
        hi = fields.get("temp_max_c", shipment.temp_max_c)
        _check_range(lo, hi)
        changed = [k for k, v in fields.items() if getattr(shipment, k) != v]
        for k in changed:
            setattr(shipment, k, fields[k])
        if changed:
            audit.record(session, "USER", "shipment_updated", "shipment", shipment_id,
                         {"fields": changed}, user_id=actor.id)
        session.commit()
        return shipment
    except Exception:
        session.rollback()
        raise


def close_shipment(session: Session, actor: User, shipment_id: str) -> Shipment:
    """Tutup pengiriman dan lepas semua perangkat terpasang dalam satu transaksi."""
    try:
        shipment = _locked(session, shipment_id)
        if shipment.status == "SELESAI":
            raise ShipmentClosed()
        now = datetime.now(timezone.utc)
        shipment.status = "SELESAI"
        shipment.closed_at = now
        session.execute(
            update(ShipmentDevice)
            .where(ShipmentDevice.shipment_id == shipment_id, ShipmentDevice.detached_at.is_(None))
            .values(detached_at=now))
        audit.record(session, "USER", "shipment_closed", "shipment", shipment_id, user_id=actor.id)
        session.commit()
        return shipment
    except Exception:
        session.rollback()
        raise
