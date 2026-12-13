from datetime import datetime, timedelta, timezone

import pytest

from app.ml.features import FEATURE_NAMES, Point, build_features

T0 = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)


def pt(id, minutes, temp, device="D1", shipment="S1"):
    return Point(id, device, shipment, T0 + timedelta(minutes=minutes), temp)


def feat(row):
    return dict(zip(FEATURE_NAMES, row))


def test_first_measurement_uses_neutral_values():
    f = feat(build_features([pt(1, 0, -18.5)])[1])
    assert f == {"temperature": -18.5, "delta": 0, "delta_per_minute": 0,
                 "gap_minutes": 0, "has_prev": 0, "trend_3": 0}


def test_delta_gap_and_trend_on_small_series():
    res = build_features([pt(1, 0, 2.0), pt(2, 5, 3.0), pt(3, 10, 5.0)])
    second = feat(res[2])
    assert second["delta"] == 1.0 and second["gap_minutes"] == 5 and second["has_prev"] == 1
    assert second["delta_per_minute"] == pytest.approx(0.2)
    assert second["trend_3"] == pytest.approx(0.2)           # dua titik: kemiringan langsung
    third = feat(res[3])
    assert third["delta"] == 2.0 and third["delta_per_minute"] == pytest.approx(0.4)
    assert third["trend_3"] == pytest.approx(0.3)            # regresi 3 titik: (5-2)/10


def test_predecessor_is_by_measured_at_not_id():
    # id 10 diukur lebih awal tetapi id-nya lebih besar (data terlambat)
    res = build_features([pt(1, 10, 4.0), pt(10, 0, 1.0)])
    assert feat(res[10])["has_prev"] == 0
    assert feat(res[1])["delta"] == 3.0 and feat(res[1])["gap_minutes"] == 10


def test_input_order_does_not_matter():
    pts = [pt(i, i * 3, float(i % 4)) for i in range(1, 9)]
    assert build_features(pts) == build_features(list(reversed(pts)))


def test_only_same_device_and_shipment_are_predecessors():
    res = build_features([
        pt(1, 0, 1.0, device="D1"), pt(2, 5, 9.0, device="D2"),
        pt(3, 10, 2.0, device="D1", shipment="S2"), pt(4, 15, 3.0, device="D1")])
    assert feat(res[2])["has_prev"] == 0
    assert feat(res[3])["has_prev"] == 0
    assert feat(res[4])["delta"] == 2.0 and feat(res[4])["gap_minutes"] == 15


def test_same_timestamp_does_not_divide_by_zero():
    res = build_features([pt(1, 0, 1.0), pt(2, 0, 2.0)])
    f = feat(res[2])
    assert f["delta_per_minute"] == 0 and f["trend_3"] == 0 and f["has_prev"] == 1


def test_long_offline_gap_is_visible():
    f = feat(build_features([pt(1, 0, 1.0), pt(2, 600, 1.0)])[2])
    assert f["gap_minutes"] == 600 and f["delta_per_minute"] == 0
