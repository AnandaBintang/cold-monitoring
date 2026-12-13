import pytest

from app.services.ice_calculator import (
    DEFAULT_PARAMS, IceModelParams, IceValidationError, calculate)


def P(*items):
    return [{"jenis": j, "berat_kg": w} for j, w in items]


def check(r, kg, pct, status=None, produk=None, luar=None):
    assert r["es_kg"] == pytest.approx(kg, abs=0.01)
    assert r["isi_pct"] == pytest.approx(pct, abs=0.1)
    if status:
        assert r["status"] == status
    if produk is not None:
        assert r["es_produk_kg"] == pytest.approx(produk, abs=0.01)
    if luar is not None:
        assert r["es_luar_kg"] == pytest.approx(luar, abs=0.01)


def test_case_a_mixed_products():
    r = calculate(P(("Tuna", 30), ("Cumi", 20)), 28, 1.5, 30)
    check(r, 15.49, 38.1, "AMAN", produk=14.80, luar=0.69)


def test_case_b_udang():
    check(calculate(P(("Udang", 40)), 25, 8, 32), 14.71, 33.0)   # eksak 14,7157; lihat catatan pembulatan


def test_case_c_negative_initial_temp_gives_no_negative_heat():
    r = calculate(P(("Layang", 20)), -1, 2, 28)
    check(r, 0.86, 10.4)
    assert r["es_produk_kg"] == 0 and r["es_kg"] > 0


def test_case_d_overload_is_a_result_not_an_error():
    r = calculate(P(("Tongkol", 100), ("Tuna", 40)), 30, 6, 30)
    check(r, 46.08, 109.0, "OVERLOAD")


def test_case_e_safe():
    check(calculate(P(("Tuna", 80)), 28, 4, 30), 24.85, 60.7, "AMAN")


def test_case_f_near_limit():
    check(calculate(P(("Tuna", 120)), 28, 4, 30), 36.35, 90.2, "MENDEKATI BATAS")


def test_case_g_zero_weight_rejected():
    with pytest.raises(IceValidationError) as e:
        calculate(P(("Tuna", 0)), 28, 4, 30)
    assert e.value.messages == ["berat harus lebih dari 0 kg"]


def test_case_h_zero_duration_rejected():
    with pytest.raises(IceValidationError) as e:
        calculate(P(("Tuna", 10)), 28, 0, 30)
    assert e.value.messages == ["durasi harus lebih dari 0 jam"]


def test_unknown_type_empty_list_and_all_errors_collected():
    with pytest.raises(IceValidationError) as e:
        calculate(P(("Salmon", -1)), 28, -2, 30)
    assert set(e.value.messages) == {
        "jenis produk tidak dikenal: Salmon", "berat harus lebih dari 0 kg",
        "durasi harus lebih dari 0 jam"}
    with pytest.raises(IceValidationError):
        calculate([], 28, 1, 30)
    with pytest.raises(IceValidationError):
        calculate(P(("Tuna", float("nan"))), 28, 1, 30)


def test_outputs_ratio_volume_and_melt_rate():
    r = calculate(P(("Tuna", 80)), 28, 4, 30)
    assert r["rasio_produk_es"] == pytest.approx(80 / r["es_kg"])
    assert r["volume_total_l"] == pytest.approx(r["volume_produk_l"] + r["volume_es_l"])
    assert r["laju_lebur_kg_per_jam"] == pytest.approx(r["es_kg"] / 4)
    assert r["kapasitas_wadah_l"] == 200


def test_no_ice_needed_gives_null_ratio():
    r = calculate(P(("Tuna", 10)), -5, 1, -3)
    assert r["es_kg"] == 0 and r["rasio_produk_es"] is None


def test_parameters_are_replaceable_without_touching_formula():
    big = IceModelParams(container_l=400.0)
    a = calculate(P(("Tuna", 120)), 28, 4, 30)
    b = calculate(P(("Tuna", 120)), 28, 4, 30, big)
    assert b["isi_pct"] == pytest.approx(a["isi_pct"] / 2) and b["status"] == "AMAN"
    assert DEFAULT_PARAMS.container_l == 200      # parameter bawaan tidak berubah


def test_module_is_standalone():
    import app.services.ice_calculator as m
    src = open(m.__file__).read()
    assert "sqlalchemy" not in src and "app.models" not in src
