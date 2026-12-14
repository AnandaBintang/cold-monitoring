from pydantic import BaseModel

from app.schemas.common import UtcDatetime
from app.schemas.detection import DetectionOut


class LastMeasurement(BaseModel):
    measured_at: UtcDatetime
    received_at: UtcDatetime
    delay_seconds: float
    temperature: float
    humidity: float | None
    device_id: str
    detection: DetectionOut


class ShipmentCard(BaseModel):
    shipment_id: str
    commodity_type: str
    origin: str | None
    destination: str | None
    temp_min_c: float | None       # batas suhu aman pengiriman, untuk indikator di kartu
    temp_max_c: float | None
    status: str                    # AKTIF atau SELESAI
    closed_at: UtcDatetime | None
    last_measurement: LastMeasurement | None   # berdasarkan measured_at terbesar
    anomaly_count: int


class DashboardSummary(BaseModel):
    active_shipments: int
    anomaly_total: int
    shipments: list[ShipmentCard]
