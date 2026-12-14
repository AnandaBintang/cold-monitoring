from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import require_role
from app.db import get_session
from app.models import User
from app.schemas.audit import AuditLogOut
from app.services import audit_view

router = APIRouter(prefix="/audit-logs")
Admin = Annotated[User, Depends(require_role("ADMINISTRATOR"))]
Db = Annotated[Session, Depends(get_session)]


@router.get("", response_model=list[AuditLogOut])
def list_audit_logs(admin: Admin, session: Db, limit: Annotated[int, Query(ge=1, le=200)] = 50):
    """Aktivitas terbaru lebih dulu. Hanya baca; rahasia tidak pernah dicatat."""
    return audit_view.recent_audit(session, limit)
