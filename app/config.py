import os

DATABASE_URL = os.environ.get(
    "DATABASE_URL", "postgresql+psycopg://coldchain:coldchain@localhost:5432/coldchain"
)
MAX_BATCH_SIZE = int(os.environ.get("MAX_BATCH_SIZE", "100"))
AHEAD_TOLERANCE_SECONDS = int(os.environ.get("AHEAD_TOLERANCE_SECONDS", "300"))
TOKEN_TTL_HOURS = int(os.environ.get("TOKEN_TTL_HOURS", "12"))
