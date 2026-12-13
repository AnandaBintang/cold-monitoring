"""M7: laporan pengiriman dalam CSV (FR-40, FR-41; keputusan A-16). Hanya membaca."""
import csv
import io
from datetime import datetime, timezone
from typing import Iterator

from sqlalchemy.orm import Session

from app.services import history

COLUMNS = [
    "shipment_id", "device_id", "event_id", "measured_at", "received_at", "delay_seconds",
    "time_flag", "temperature", "humidity", "vibration", "light_lux", "latitude", "longitude",
    "label", "model_version", "analyzed_at",
]
_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def _text(value: str) -> str:
    """Cegah injeksi rumus di Excel: teks dari perangkat yang diawali =, +, -, @ diberi tanda kutip."""
    return "'" + value if value.startswith(_FORMULA_PREFIXES) else value


def _utc(value: datetime | None) -> str:
    if value is None:
        return ""
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _num(value) -> str:
    return "" if value is None else repr(value)


def _row(shipment_id: str, m: dict) -> list[str]:
    d = m["detection"]
    return [
        shipment_id, _text(m["device_id"]), _text(m["event_id"]), _utc(m["measured_at"]),
        _utc(m["received_at"]), "%.0f" % m["delay_seconds"], m["time_flag"],
        _num(m["temperature"]), _num(m["humidity"]), _num(m["vibration"]), _num(m["light_lux"]),
        _num(m["latitude"]), _num(m["longitude"]),
        d["label"] or "", d["model_version"] or "", _utc(d["analyzed_at"]),
    ]


def shipment_csv(session: Session, shipment_id: str) -> Iterator[str]:
    """Hasilkan CSV per baris, urut `measured_at`. Pengukuran belum dianalisis: kolom label kosong."""
    data = history.traceability(session, shipment_id)   # lempar ShipmentNotFound bila tidak ada
    sid = data["shipment"].shipment_id
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\r\n")

    def flush() -> str:
        text = buf.getvalue()
        buf.seek(0)
        buf.truncate()
        return text

    writer.writerow(COLUMNS)
    yield flush()
    for m in data["measurements"]:
        writer.writerow(_row(sid, m))
        yield flush()
