"""Fitur deteksi anomali. Satu definisi untuk pelatihan dan inferensi (tanpa train-serve skew).

Pendahulu sebuah pengukuran ditentukan oleh `measured_at` pada perangkat dan pengiriman
yang sama, bukan oleh `id` atau `received_at`. Modul ini murni: tanpa database dan tanpa
numpy, supaya mudah diuji.
"""
from dataclasses import dataclass
from datetime import datetime

FEATURE_NAMES = [
    "temperature", "delta", "delta_per_minute", "gap_minutes", "has_prev", "trend_3",
]
TREND_WINDOW = 3
# Jumlah pengukuran sebelum titik awal pemrosesan yang dibutuhkan sebagai konteks.
CONTEXT_POINTS = TREND_WINDOW - 1


@dataclass(frozen=True)
class Point:
    id: int
    device_id: str
    shipment_id: str
    measured_at: datetime
    temperature: float


def _minutes(a: datetime, b: datetime) -> float:
    return (b - a).total_seconds() / 60.0


def _slope(window: list[Point]) -> float:
    """Kemiringan kuadrat terkecil, derajat C per menit. 0 bila kurang dari dua titik atau waktu sama."""
    if len(window) < 2:
        return 0.0
    t0 = window[0].measured_at
    xs = [_minutes(t0, p.measured_at) for p in window]
    ys = [p.temperature for p in window]
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    den = sum((x - mx) ** 2 for x in xs)
    if den == 0:
        return 0.0
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / den


def _series_features(series: list[Point]) -> dict[int, list[float]]:
    out: dict[int, list[float]] = {}
    for i, cur in enumerate(series):
        if i == 0:
            # D-07 / A-11: tanpa pendahulu, fitur selisih dan tren bernilai netral.
            out[cur.id] = [cur.temperature, 0.0, 0.0, 0.0, 0.0, 0.0]
            continue
        prev = series[i - 1]
        gap = _minutes(prev.measured_at, cur.measured_at)
        delta = cur.temperature - prev.temperature
        per_min = delta / gap if gap > 0 else 0.0
        trend = _slope(series[max(0, i - TREND_WINDOW + 1): i + 1])
        out[cur.id] = [cur.temperature, delta, per_min, gap, 1.0, trend]
    return out


def build_features(points: list[Point]) -> dict[int, list[float]]:
    """Fitur per `Point.id`, urutan kolom mengikuti `FEATURE_NAMES`.

    Titik dikelompokkan per `(device_id, shipment_id)` lalu diurutkan menurut
    `(measured_at, id)`; `id` hanya pemutus seri agar hasil deterministik.
    """
    groups: dict[tuple[str, str], list[Point]] = {}
    for p in points:
        groups.setdefault((p.device_id, p.shipment_id), []).append(p)
    result: dict[int, list[float]] = {}
    for series in groups.values():
        series.sort(key=lambda p: (p.measured_at, p.id))
        result.update(_series_features(series))
    return result
