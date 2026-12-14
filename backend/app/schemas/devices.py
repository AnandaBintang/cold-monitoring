from datetime import datetime

from pydantic import BaseModel, Field
from app.schemas.common import UtcDatetime


class DeviceCreate(BaseModel):
    device_id: str = Field(min_length=1, max_length=50, pattern=r"^[A-Za-z0-9._-]+$")
    description: str | None = Field(default=None, max_length=150)


class DeviceOut(BaseModel):
    device_id: str
    description: str | None
    is_active: bool
    registered_at: UtcDatetime
    # Pengiriman aktif yang sedang memakai perangkat ini (null bila tidak dipakai). Hanya diisi di daftar.
    active_shipment_id: str | None = None


class DeviceUpdate(BaseModel):
    is_active: bool


class DeviceCreated(DeviceOut):
    # Hanya muncul di respons pembuatan; server hanya menyimpan hash-nya.
    credential: str
