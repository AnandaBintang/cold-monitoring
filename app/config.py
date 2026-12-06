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
