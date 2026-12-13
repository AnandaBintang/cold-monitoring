from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import require_role
from app.db import get_session
from app.models import User
from app.schemas.devices import DeviceCreate, DeviceCreated, DeviceOut
from app.services import devices

router = APIRouter(prefix="/devices")
Admin = Annotated[User, Depends(require_role("ADMINISTRATOR"))]
Db = Annotated[Session, Depends(get_session)]


def _out(d) -> dict:
    return {"device_id": d.device_id, "description": d.description,
            "is_active": d.is_active, "registered_at": d.registered_at}


@router.get("", response_model=list[DeviceOut])
def list_devices(admin: Admin, session: Db):
    return [_out(d) for d in devices.list_devices(session)]


@router.post("", response_model=DeviceCreated, status_code=201)
def register_device(payload: DeviceCreate, admin: Admin, session: Db):
    try:
        device, credential = devices.register_device(
            session, admin, payload.device_id, payload.description)
    except devices.DuplicateDevice:
        raise HTTPException(409, "Device ID sudah terdaftar.")
    return {**_out(device), "credential": credential}
