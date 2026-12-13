"""M3: registrasi perangkat (FR-07)."""
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Device, User
from app.security import hash_credential, new_device_credential
from app.services import audit


class DuplicateDevice(Exception):
    pass


def list_devices(session: Session) -> list[Device]:
    return list(session.scalars(select(Device).order_by(Device.device_id)))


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
