import os

DATABASE_URL = os.environ.get(
    "DATABASE_URL", "postgresql+psycopg://coldchain:coldchain@localhost:5432/coldchain"
)
MAX_BATCH_SIZE = int(os.environ.get("MAX_BATCH_SIZE", "100"))
AHEAD_TOLERANCE_SECONDS = int(os.environ.get("AHEAD_TOLERANCE_SECONDS", "300"))
TOKEN_TTL_HOURS = int(os.environ.get("TOKEN_TTL_HOURS", "12"))
# Deteksi anomali: lokasi artefak model, interval polling worker (NFR-04: di bawah 60 detik),
# dan batas waktu job RUNNING sebelum dianggap macet.
MODEL_PATH = os.environ.get("MODEL_PATH", "ml/models/current.joblib")
WORKER_POLL_SECONDS = float(os.environ.get("WORKER_POLL_SECONDS", "10"))
JOB_TIMEOUT_SECONDS = int(os.environ.get("JOB_TIMEOUT_SECONDS", "600"))
# Zona waktu yang dipakai hanya untuk tampilan laporan CSV. Data tetap disimpan dan dilayani dalam UTC.
REPORT_TIMEZONE = os.environ.get("REPORT_TIMEZONE", "Asia/Jakarta")


def parse_cors_origins(raw: str) -> list[str]:
    """Daftar origin dipisah koma. Wildcard dan origin yang salah bentuk ditolak saat start,
    karena origin salah akan diam-diam tidak pernah cocok dan wildcard membuka API ke semua situs."""
    from urllib.parse import urlsplit
    origins = []
    for item in (part.strip() for part in raw.split(",")):
        if not item:
            continue
        if "*" in item:
            raise ValueError("CORS_ORIGINS tidak boleh memuat wildcard: %r" % item)
        parts = urlsplit(item)
        if parts.scheme not in ("http", "https") or not parts.netloc or parts.path or parts.query or parts.fragment:
            raise ValueError(
                "CORS_ORIGINS harus berbentuk scheme://host[:port] tanpa path atau garis miring akhir: %r" % item)
        origins.append(item)
    return origins


# Kosong (bawaan) berarti CORS tidak diaktifkan sama sekali.
CORS_ORIGINS = parse_cors_origins(os.environ.get("CORS_ORIGINS", ""))
