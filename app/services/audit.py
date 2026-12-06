"""M8: pencatatan `audit_logs`. Tidak melakukan commit; mengikuti transaksi pemanggil."""
import json

from sqlalchemy.orm import Session

from app.models import AuditLog


def record(session: Session, actor_type: str, action: str, entity: str,
           entity_id: str | None = None, detail: dict | None = None,
           user_id: int | None = None) -> None:
    """Tambahkan satu baris audit. `detail` tidak boleh memuat rahasia."""
    session.add(AuditLog(
        user_id=user_id, actor_type=actor_type, action=action, entity=entity,
        entity_id=(entity_id or "")[:64] or None,
        detail=json.dumps(detail) if detail else None,
    ))
