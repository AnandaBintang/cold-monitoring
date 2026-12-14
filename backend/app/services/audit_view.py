"""Pembacaan `audit_logs` dan `sync_logs` untuk tampilan administrasi dan laporan. Hanya membaca."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AuditLog, ShipmentDevice, SyncLog, User


def recent_audit(session: Session, limit: int) -> list[dict]:
    rows = session.execute(
        select(AuditLog, User.full_name).outerjoin(User, User.id == AuditLog.user_id)
        .order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).limit(limit))
    return [{"id": a.id, "created_at": a.created_at, "actor_type": a.actor_type, "actor_name": name,
             "action": a.action, "entity": a.entity, "entity_id": a.entity_id} for a, name in rows]


def shipment_syncs(session: Session, shipment_id: str, limit: int) -> list[SyncLog]:
    """Pengiriman data dari perangkat yang terpasang pada pengiriman ini, selama masa pemasangannya.

    `sync_logs` tidak menyimpan shipment_id (satu kiriman milik satu perangkat), jadi dikaitkan lewat
    masa pemasangan. Perangkat yang dipasang di pengiriman lain pada waktu berbeda tidak ikut.
    """
    q = (select(SyncLog).join(ShipmentDevice, ShipmentDevice.device_id == SyncLog.device_id)
         .where(ShipmentDevice.shipment_id == shipment_id,
                SyncLog.received_at >= ShipmentDevice.attached_at,
                (ShipmentDevice.detached_at.is_(None)) | (SyncLog.received_at <= ShipmentDevice.detached_at))
         .order_by(SyncLog.received_at.desc(), SyncLog.id.desc()).limit(limit))
    return list(session.scalars(q))
