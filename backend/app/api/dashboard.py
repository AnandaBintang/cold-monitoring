from typing import Annotated, Literal

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db import get_session
from app.models import User
from app.schemas.dashboard import DashboardSummary
from app.services import dashboard

router = APIRouter(prefix="/dashboard")


@router.get("/summary", response_model=DashboardSummary)
def get_summary(user: Annotated[User, Depends(get_current_user)],
                session: Annotated[Session, Depends(get_session)],
                status: Literal["AKTIF", "SELESAI"] = "AKTIF"):
    return dashboard.summary(session, status)
