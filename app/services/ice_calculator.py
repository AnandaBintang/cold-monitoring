"""M9: kalkulator kebutuhan es (FR-42 sampai FR-45). Bukan AI.

Rumus dan parameter milik tim Teknik Logistik (lihat docs/ICE_CALCULATOR.md). Modul ini
berdiri sendiri: fungsi murni, tanpa database, tanpa model sensor. Jangan mengubah rumus
atau parameter tanpa konfirmasi tim tersebut.
"""
import math
from dataclasses import dataclass, field


@dataclass(frozen=True)
class IceModelParams:
    """Parameter terpusat. Ganti nilai di sini (atau berikan instance lain), bukan rumusnya."""
    # jenis: (cp kJ/kg.K, densitas kg/L)
    products: dict[str, tuple[float, float]] = field(default_factory=lambda: {
        "Tuna": (3.43, 1.05),
        "Cumi": (3.68, 1.03),
        "Tongkol": (3.45, 1.04),
        "Layang": (3.50, 1.04),
        "Udang": (3.60, 1.02),
    })
    container_l: float = 200.0           # D-16: dimensi wadah masih asumsi
    u_w_m2k: float = 0.552
    area_m2: float = 2.585
    ice_bulk_density_kg_l: float = 0.55
    latent_heat_kj_kg: float = 334.0
    safe_limit_pct: float = 85.0
    full_limit_pct: float = 100.0


DEFAULT_PARAMS = IceModelParams()


class IceValidationError(Exception):
    def __init__(self, messages: list[str]):
        super().__init__("; ".join(messages))
        self.messages = messages


def _finite(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def validate(products: list[dict], initial_temp_c, duration_h, outside_temp_c,
             params: IceModelParams = DEFAULT_PARAMS) -> None:
    """Kumpulkan semua pelanggaran, lalu lempar `IceValidationError`. Pesan mengikuti SRS."""
    errors: list[str] = []
    if not products:
        errors.append("daftar produk tidak boleh kosong")
    for p in products:
        if p.get("jenis") not in params.products:
            errors.append("jenis produk tidak dikenal: %s" % p.get("jenis"))
        w = p.get("berat_kg")
        if not _finite(w) or w <= 0:
            errors.append("berat harus lebih dari 0 kg")
    if not _finite(duration_h) or duration_h <= 0:
        errors.append("durasi harus lebih dari 0 jam")
    if not _finite(initial_temp_c):
        errors.append("suhu awal harus berupa angka")
    if not _finite(outside_temp_c):
        errors.append("suhu luar harus berupa angka")
    if errors:
        raise IceValidationError(list(dict.fromkeys(errors)))   # tanpa pesan ganda


def calculate(products: list[dict], initial_temp_c: float, duration_h: float,
              outside_temp_c: float, params: IceModelParams = DEFAULT_PARAMS) -> dict:
    validate(products, initial_temp_c, duration_h, outside_temp_c, params)

    q_product = sum(p["berat_kg"] * params.products[p["jenis"]][0] * max(0.0, initial_temp_c)
                    for p in products)                                         # kJ
    q_trans = (params.u_w_m2k * params.area_m2 * max(0.0, outside_temp_c)
               * duration_h * 3600 / 1000)                                     # kJ
    ice_product = q_product / params.latent_heat_kj_kg
    ice_outside = q_trans / params.latent_heat_kj_kg
    ice = (q_product + q_trans) / params.latent_heat_kj_kg

    product_volume = sum(p["berat_kg"] / params.products[p["jenis"]][1] for p in products)
    ice_volume = ice / params.ice_bulk_density_kg_l
    volume = product_volume + ice_volume
    fill_pct = volume / params.container_l * 100

    if fill_pct <= params.safe_limit_pct:
        status = "AMAN"
    elif fill_pct <= params.full_limit_pct:
        status = "MENDEKATI BATAS"
    else:
        status = "OVERLOAD"        # bukan galat: hasil tetap dikembalikan

    total_weight = sum(p["berat_kg"] for p in products)
    return {
        "es_kg": ice,
        "es_produk_kg": ice_product,
        "es_luar_kg": ice_outside,
        "berat_produk_kg": total_weight,
        "rasio_produk_es": (total_weight / ice) if ice > 0 else None,
        "volume_produk_l": product_volume,
        "volume_es_l": ice_volume,
        "volume_total_l": volume,
        "kapasitas_wadah_l": params.container_l,
        "isi_pct": fill_pct,
        "status": status,
        "laju_lebur_kg_per_jam": ice / duration_h,
    }
