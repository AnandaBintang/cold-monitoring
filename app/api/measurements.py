from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import APIKeyHeader
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db import get_session
from app.services import ingestion

router = APIRouter()
device_key_scheme = APIKeyHeader(name="X-Device-Key", auto_error=False,
                                 description="Kredensial perangkat dari POST /devices")


class IngestRequest(BaseModel):
    device_id: str = Field(min_length=1, max_length=50)
    shipment_id: str = Field(min_length=1, max_length=30)
    # Item divalidasi satu per satu agar satu item cacat tidak menggagalkan seluruh batch.
    measurements: list[Any] = Field(min_length=1)


@router.post("/measurements")
def post_measurements(
    payload: IngestRequest,
    session: Annotated[Session, Depends(get_session)],
    x_device_key: Annotated[str | None, Depends(device_key_scheme)] = None,
):
    try:
        result = ingestion.receive_batch(
            session, payload.device_id, payload.shipment_id, x_device_key, payload.measurements)
    except ingestion.AuthError:
        raise HTTPException(401, "Autentikasi perangkat gagal.")
    except ingestion.RelationError:
        raise HTTPException(403, "Perangkat tidak terkait dengan Shipment ID ini.")
    except ingestion.BatchTooLarge:
        raise HTTPException(413, "Jumlah item melebihi batas satu permintaan.")
    except ingestion.IngestFailed:
        raise HTTPException(503, "Data belum tersimpan. Kirim ulang permintaan yang sama.")
    return {
        "accepted": result.accepted,
        "duplicates": result.duplicates,
        "rejected": result.rejected,
    }
