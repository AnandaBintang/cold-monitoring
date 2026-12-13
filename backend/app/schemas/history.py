from pydantic import BaseModel

from app.schemas.common import UtcDatetime
from app.schemas.detection import DetectionOut
from app.schemas.shipments import AttachmentOut, ShipmentOut


class MeasurementOut(BaseModel):
    measurement_id: int
    event_id: str
    device_id: str
    measured_at: UtcDatetime      # waktu sensor
    received_at: UtcDatetime      # waktu server menerima; tidak pernah dipertukarkan
    delay_seconds: float          # received_at - measured_at; besar berarti data tertunda (offline)
    time_flag: str
    temperature: float
    humidity: float | None
    vibration: float | None
    light_lux: float | None
    latitude: float | None        # keduanya terisi atau keduanya null (FR-37)
    longitude: float | None
    detection: DetectionOut


class MeasurementPage(BaseModel):
    items: list[MeasurementOut]
    next_cursor: str | None       # kosong pada halaman terakhir


class TraceabilitySummary(BaseModel):
    total_measurements: int
    analyzed: int
    not_analyzed: int
    anomalies: int
    first_measured_at: UtcDatetime | None
    last_measured_at: UtcDatetime | None


class Traceability(BaseModel):
    shipment: ShipmentOut
    devices: list[AttachmentOut]
    summary: TraceabilitySummary
    measurements: list[MeasurementOut]
