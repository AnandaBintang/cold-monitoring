from pydantic import BaseModel

from app.schemas.common import UtcDatetime


class AuditLogOut(BaseModel):
    id: int
    created_at: UtcDatetime
    actor_type: str               # USER, DEVICE, atau SYSTEM
    actor_name: str | None        # nama lengkap pengguna bila USER
    action: str
    entity: str
    entity_id: str | None


class SyncLogOut(BaseModel):
    received_at: UtcDatetime
    device_id: str
    items_total: int
    items_accepted: int
    items_duplicate: int
    items_rejected: int
