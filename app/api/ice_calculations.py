from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse

from app.api.deps import get_current_user
from app.models import User
from app.schemas.ice_calculator import IceRequest, IceResponse
from app.services import ice_calculator

router = APIRouter()


@router.post("/ice-calculations", response_model=IceResponse)
def calculate(payload: IceRequest, user: Annotated[User, Depends(get_current_user)]):
    # Tanpa Session: perhitungan tidak menyentuh database dan tidak menyimpan hasil (FR-45).
    try:
        return ice_calculator.calculate(
            [p.model_dump() for p in payload.produk], payload.suhu_awal_c,
            payload.durasi_jam, payload.suhu_luar_c)
    except ice_calculator.IceValidationError as exc:
        return JSONResponse(status_code=422, content={
            "detail": "; ".join(exc.messages), "errors": exc.messages})
