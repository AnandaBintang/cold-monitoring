"""Penerimaan pengukuran (modul M4).

Urutan sesuai SDD: autentikasi perangkat, relasi perangkat dan Shipment ID, batas ukuran
batch, validasi per item, lalu satu transaksi yang menyimpan item valid, mencatat
sync_logs, dan membuat job analisis. Acknowledgment hanya dikembalikan setelah COMMIT.
"""
import json
import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app import config
from app.models import (
    AnalysisJob, AuditLog, Device, Measurement, ShipmentDevice, SyncLog,
)
from app.security import hash_credential, verify_credential
from app.services.validation import validate_item

log = logging.getLogger(__name__)
_DUMMY_HASH = hash_credential("dummy")


class AuthError(Exception):
    pass


class RelationError(Exception):
    pass


class BatchTooLarge(Exception):
    pass


class IngestFailed(Exception):
    pass


@dataclass
class IngestResult:
    accepted: list[str] = field(default_factory=list)
    duplicates: list[str] = field(default_factory=list)
    rejected: list[dict] = field(default_factory=list)


def _audit(session: Session, action: str, entity: str, entity_id: str | None, detail: dict | None = None):
    session.add(AuditLog(
        actor_type="DEVICE", action=action, entity=entity,
        entity_id=(entity_id or "")[:64] or None,
        detail=json.dumps(detail) if detail else None,
    ))


def _enqueue_job(session: Session, device_id: str, shipment_id: str, from_measured_at: datetime):
    """Satu job PENDING per perangkat dan pengiriman; data lebih lama menurunkan batas awalnya."""
    stmt = pg_insert(AnalysisJob).values(
        device_id=device_id, shipment_id=shipment_id,
        from_measured_at=from_measured_at, status="PENDING")
    stmt = stmt.on_conflict_do_update(
        index_elements=[AnalysisJob.device_id, AnalysisJob.shipment_id],
        index_where=AnalysisJob.status == "PENDING",
        set_={"from_measured_at": func.least(AnalysisJob.from_measured_at, stmt.excluded.from_measured_at)},
    )
    session.execute(stmt)


def _authenticate(session: Session, device_id: str, credential: str | None) -> Device:
    device = session.get(Device, device_id)
    stored = device.credential_hash if device else _DUMMY_HASH
    ok = verify_credential(credential or "", stored)
    if device is None or not device.is_active or not ok:
        _audit(session, "device_auth_failed", "device", device_id)
        session.commit()
        raise AuthError()
    return device


def receive_batch(session: Session, device_id: str, shipment_id: str,
                  credential: str | None, items: list) -> IngestResult:
    now = datetime.now(timezone.utc)
    _authenticate(session, device_id, credential)

    link = session.get(ShipmentDevice, (shipment_id, device_id))
    if link is None:
        _audit(session, "device_shipment_mismatch", "shipment", shipment_id, {"device_id": device_id})
        session.commit()
        raise RelationError()
    if len(items) > config.MAX_BATCH_SIZE:
        raise BatchTooLarge()

    result = IngestResult()
    ahead_limit = now + timedelta(seconds=config.AHEAD_TOLERANCE_SECONDS)
    try:
        # CHECK total = diterima + duplikat + ditolak berlaku sejak INSERT, sehingga nilai awal
        # menganggap semua item ditolak. Angka final diisi sebelum COMMIT.
        sync = SyncLog(device_id=device_id, received_at=now, items_total=len(items),
                       items_accepted=0, items_duplicate=0, items_rejected=len(items))
        session.add(sync)
        session.flush()

        earliest: datetime | None = None
        conflicts: list[str] = []
        for index, raw in enumerate(items):
            item, reason = validate_item(raw)
            if item is not None and (
                item["measured_at"] < link.attached_at
                or (link.detached_at is not None and item["measured_at"] > link.detached_at)
            ):
                reason = "measured_at_outside_attachment"
            if reason is not None:
                event_id = raw.get("event_id") if isinstance(raw, dict) else None
                result.rejected.append({
                    "index": index,
                    "event_id": event_id if isinstance(event_id, str) else None,
                    "reason": reason,
                })
                continue

            time_flag = "AHEAD" if item["measured_at"] > ahead_limit else "NORMAL"
            stmt = (
                pg_insert(Measurement)
                .values(device_id=device_id, shipment_id=shipment_id, sync_log_id=sync.id,
                        received_at=now, time_flag=time_flag, **item)
                .on_conflict_do_nothing(constraint="uq_measurements_device_event")
                .returning(Measurement.id)
            )
            if session.execute(stmt).scalar_one_or_none() is not None:
                result.accepted.append(item["event_id"])
                if earliest is None or item["measured_at"] < earliest:
                    earliest = item["measured_at"]
            else:
                result.duplicates.append(item["event_id"])
                existing = session.execute(
                    select(Measurement.measured_at, Measurement.temperature_c).where(
                        Measurement.device_id == device_id,
                        Measurement.event_id == item["event_id"])
                ).one()
                if existing.measured_at != item["measured_at"] or existing.temperature_c != item["temperature_c"].quantize(existing.temperature_c):
                    conflicts.append(item["event_id"])

        sync.items_accepted = len(result.accepted)
        sync.items_duplicate = len(result.duplicates)
        sync.items_rejected = len(result.rejected)
        if earliest is not None:
            _enqueue_job(session, device_id, shipment_id, earliest)
        for event_id in conflicts:
            _audit(session, "event_id_conflict", "measurement", event_id, {"device_id": device_id})
        if result.rejected:
            _audit(session, "items_rejected", "sync_log", str(sync.id),
                   {"device_id": device_id, "count": len(result.rejected)})
        session.commit()
    except Exception:
        session.rollback()
        log.exception("Penyimpanan batch gagal")
        raise IngestFailed()
    return result
