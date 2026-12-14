from datetime import datetime
from decimal import Decimal

from pydantic import AwareDatetime, BaseModel, Field
from app.schemas.common import UtcDatetime

class ShipmentCreate(BaseModel):
    commodity_type: str = Field(min_length=1, max_length=60)
    temp_min_c: Decimal | None = Field(default=None, max_digits=5, decimal_places=2, ge=-100, le=100)
    temp_max_c: Decimal | None = Field(default=None, max_digits=5, decimal_places=2, ge=-100, le=100)
    origin: str | None = Field(default=None, max_length=100)
    destination: str | None = Field(default=None, max_length=100)
    driver_name: str | None = Field(default=None, max_length=100)


class ShipmentUpdate(BaseModel):
    """Field yang tidak dikirim tidak berubah. Status hanya berubah lewat /close."""
    commodity_type: str | None = Field(default=None, min_length=1, max_length=60)
    temp_min_c: Decimal | None = Field(default=None, max_digits=5, decimal_places=2, ge=-100, le=100)
    temp_max_c: Decimal | None = Field(default=None, max_digits=5, decimal_places=2, ge=-100, le=100)
    origin: str | None = Field(default=None, max_length=100)
    destination: str | None = Field(default=None, max_length=100)
    driver_name: str | None = Field(default=None, max_length=100)


class ShipmentOut(BaseModel):
    shipment_id: str
    commodity_type: str
    temp_min_c: float | None
    temp_max_c: float | None
    origin: str | None
    destination: str | None
    driver_name: str | None
    status: str
    created_at: UtcDatetime
    closed_at: UtcDatetime | None


class AttachDevice(BaseModel):
    device_id: str = Field(min_length=1, max_length=50)
    # Opsional; bila kosong memakai waktu server. Harus bertimezone dan tidak di masa depan.
    attached_at: AwareDatetime | None = None


class AttachmentOut(BaseModel):
    shipment_id: str
    device_id: str
    attached_at: UtcDatetime
    detached_at: UtcDatetime | None


class ShipmentDetail(ShipmentOut):
    # Perangkat yang pernah terpasang (urut waktu pasang), termasuk yang sudah dilepas.
    devices: list[AttachmentOut]
