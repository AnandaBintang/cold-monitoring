"""M3: registrasi perangkat (FR-07)."""
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Device, Shipment, ShipmentDevice, User
from app.security import hash_credential, new_device_credential
from app.services import audit


class DuplicateDevice(Exception):
    pass


def list_devices(session: Session) -> list[Device]:
    return list(session.scalars(select(Device).order_by(Device.device_id)))


class DeviceNotFound(Exception):
    pass


def active_shipments(session: Session) -> dict[str, str]:
    """Peta device_id -> shipment_id untuk perangkat yang masih terpasang pada pengiriman aktif."""
    rows = session.execute(
        select(ShipmentDevice.device_id, ShipmentDevice.shipment_id)
        .join(Shipment, Shipment.shipment_id == ShipmentDevice.shipment_id)
        .where(ShipmentDevice.detached_at.is_(None), Shipment.status == "AKTIF"))
    return {d: s for d, s in rows}


def set_active(session: Session, actor: User, device_id: str, is_active: bool) -> Device:
    """Aktifkan atau nonaktifkan perangkat. Perangkat nonaktif ditolak saat mengirim data (401)."""
    device = session.get(Device, device_id, with_for_update=True)
    if device is None:
        session.rollback()
        raise DeviceNotFound()
    if device.is_active != is_active:
        device.is_active = is_active
        audit.record(session, "USER", "device_activated" if is_active else "device_deactivated",
                     "device", device_id, user_id=actor.id)
    session.commit()
    return device


def register_device(session: Session, actor: User, device_id: str,
                    description: str | None) -> tuple[Device, str]:
    """Kembalikan perangkat dan kredensial asli. Kredensial tidak dapat dibaca lagi setelah ini."""
    credential = new_device_credential()
    device = Device(device_id=device_id, description=description,
                    credential_hash=hash_credential(credential))
    session.add(device)
    try:
        session.flush()
    except IntegrityError:
        session.rollback()
        raise DuplicateDevice()
    audit.record(session, "USER", "device_registered", "device", device_id, user_id=actor.id)
    session.commit()
    return device, credential
