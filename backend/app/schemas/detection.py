from datetime import datetime
from typing import Literal

from pydantic import BaseModel
from app.schemas.common import UtcDatetime


class DetectionOut(BaseModel):
    """Hasil deteksi pada respons riwayat dan anomali (NFR-21).

    Ketiga field bernilai null bila pengukuran belum dianalisis.
    """
    label: Literal["Normal", "Anomali"] | None = None
    model_version: str | None = None
    analyzed_at: UtcDatetime | None = None
