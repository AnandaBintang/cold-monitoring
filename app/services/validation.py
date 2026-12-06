"""Validasi satu item pengukuran. Mengembalikan (nilai_terparse, None) atau (None, kode_alasan)."""
import math
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

# (nama field, nama kolom, batas bawah, batas atas, kode alasan rentang)
OPTIONAL_NUMERIC = (
    ("humidity", "humidity_pct", Decimal(0), Decimal(100), "humidity_out_of_range"),
    ("vibration", "vibration", Decimal(-100000), Decimal(100000), "vibration_out_of_range"),
    ("light_lux", "light_lux", Decimal(0), Decimal(10**8), "light_lux_out_of_range"),
    ("latitude", "latitude", Decimal(-90), Decimal(90), "latitude_out_of_range"),
    ("longitude", "longitude", Decimal(-180), Decimal(180), "longitude_out_of_range"),
)
TEMP_LIMIT = Decimal(10000)  # sesuai kapasitas kolom NUMERIC(6,2)


def _number(value: Any) -> Decimal | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return Decimal(str(value))


def validate_item(raw: Any) -> tuple[dict | None, str | None]:
    if not isinstance(raw, dict):
        return None, "item_not_object"

    event_id = raw.get("event_id")
    if event_id is None or event_id == "":
        return None, "event_id_missing"
    if not isinstance(event_id, str) or len(event_id) > 64:
        return None, "event_id_invalid"

    ts = raw.get("measured_at")
    if ts is None:
        return None, "measured_at_missing"
    if not isinstance(ts, str):
        return None, "measured_at_invalid"
    try:
        measured_at = datetime.fromisoformat(ts)
    except ValueError:
        return None, "measured_at_invalid"
    if measured_at.tzinfo is None:
        return None, "measured_at_no_timezone"
    measured_at = measured_at.astimezone(timezone.utc)

    if "temperature" not in raw or raw["temperature"] is None:
        return None, "temperature_missing"
    temperature = _number(raw["temperature"])
    if temperature is None:
        return None, "temperature_not_numeric"
    if abs(temperature) >= TEMP_LIMIT:
        return None, "temperature_out_of_range"

    item = {"event_id": event_id, "measured_at": measured_at, "temperature_c": temperature}
    for field, column, low, high, range_code in OPTIONAL_NUMERIC:
        if raw.get(field) is None:
            item[column] = None
            continue
        value = _number(raw[field])
        if value is None:
            return None, field + "_not_numeric"
        if not (low <= value <= high):
            return None, range_code
        item[column] = value
    return item, None
