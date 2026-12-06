from pydantic import BaseModel


class IceProduct(BaseModel):
    jenis: str
    berat_kg: float


class IceRequest(BaseModel):
    # Aturan nilai (berat dan durasi lebih dari 0, jenis dikenal) diperiksa di service
    # supaya pesan galat mengikuti SRS, bukan pesan bawaan validator.
    produk: list[IceProduct]
    suhu_awal_c: float
    durasi_jam: float
    suhu_luar_c: float


class IceResponse(BaseModel):
    es_kg: float
    es_produk_kg: float
    es_luar_kg: float
    berat_produk_kg: float
    rasio_produk_es: float | None
    volume_produk_l: float
    volume_es_l: float
    volume_total_l: float
    kapasitas_wadah_l: float
    isi_pct: float
    status: str
    laju_lebur_kg_per_jam: float
