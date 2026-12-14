from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import require_role
from app.db import get_session
from app.models import User
from app.schemas.devices import DeviceCreate, DeviceCreated, DeviceOut, DeviceUpdate
from app.services import devices

router = APIRouter(prefix="/devices")
Admin = Annotated[User, Depends(require_role("ADMINISTRATOR"))]
Staff = Annotated[User, Depends(require_role("ADMINISTRATOR", "OPERATOR"))]   # memilih perangkat saat membuat pengiriman
Db = Annotated[Session, Depends(get_session)]


def _out(d) -> dict:
    return {"device_id": d.device_id, "description": d.description,
            "is_active": d.is_active, "registered_at": d.registered_at}


@router.get("", response_model=list[DeviceOut])
def list_devices(user: Staff, session: Db):
    in_use = devices.active_shipments(session)
    return [{**_out(d), "active_shipment_id": in_use.get(d.device_id)}
            for d in devices.list_devices(session)]


@router.put("/{device_id}", response_model=DeviceOut)
def update_device(device_id: str, payload: DeviceUpdate, admin: Admin, session: Db):
    try:
        device = devices.set_active(session, admin, device_id, payload.is_active)
    except devices.DeviceNotFound:
        raise HTTPException(404, "Perangkat tidak ditemukan.")
    return _out(device)


@router.post("", response_model=DeviceCreated, status_code=201)
def register_device(payload: DeviceCreate, admin: Admin, session: Db):
    try:
        device, credential = devices.register_device(
            session, admin, payload.device_id, payload.description)
    except devices.DuplicateDevice:
        raise HTTPException(409, "Device ID sudah terdaftar.")
    return {**_out(device), "credential": credential}
