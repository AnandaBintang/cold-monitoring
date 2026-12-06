"""M2: kelola pengguna (FR-03). Pengguna tidak dihapus, hanya dinonaktifkan."""
import json

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import AuditLog, User
from app.security import hash_password


class DuplicateUsername(Exception):
    pass


class UserNotFound(Exception):
    pass


class LastAdministrator(Exception):
    """Perubahan akan menyisakan nol Administrator aktif."""


def _audit(session: Session, actor: User, action: str, target_id: int, detail: dict | None = None):
    session.add(AuditLog(
        user_id=actor.id, actor_type="USER", action=action, entity="user",
        entity_id=str(target_id), detail=json.dumps(detail) if detail else None))


def list_users(session: Session) -> list[User]:
    return list(session.scalars(select(User).order_by(User.id)))


def get_user(session: Session, user_id: int) -> User:
    user = session.get(User, user_id)
    if user is None:
        raise UserNotFound()
    return user


def create_user(session: Session, actor: User, username: str, full_name: str,
                password: str, role: str) -> User:
    user = User(username=username, full_name=full_name, role=role,
                password_hash=hash_password(password))
    session.add(user)
    try:
        session.flush()  # UNIQUE(username) menjadi penentu; tanpa cek-lalu-sisip
    except IntegrityError:
        session.rollback()
        raise DuplicateUsername()
    _audit(session, actor, "user_created", user.id, {"username": username, "role": role})
    session.commit()
    return user


def update_user(session: Session, actor: User, user_id: int, *, full_name: str | None = None,
                password: str | None = None, role: str | None = None,
                is_active: bool | None = None) -> User:
    try:
        # Kunci semua Administrator aktif agar dua permintaan paralel tidak
        # sama-sama lolos pemeriksaan "administrator terakhir".
        admins = list(session.scalars(
            select(User).where(User.role == "ADMINISTRATOR", User.is_active.is_(True))
            .order_by(User.id).with_for_update()))
        user = session.scalar(select(User).where(User.id == user_id).with_for_update())
        if user is None:
            raise UserNotFound()

        new_role = role if role is not None else user.role
        new_active = is_active if is_active is not None else user.is_active
        was_active_admin = user.role == "ADMINISTRATOR" and user.is_active
        stays_active_admin = new_role == "ADMINISTRATOR" and new_active
        if was_active_admin and not stays_active_admin and len(admins) <= 1:
            raise LastAdministrator()

        changed = []
        if full_name is not None and full_name != user.full_name:
            user.full_name = full_name
            changed.append("full_name")
        if role is not None and role != user.role:
            user.role = role
            changed.append("role")
        if is_active is not None and is_active != user.is_active:
            user.is_active = is_active
            changed.append("is_active")
        if password is not None:
            user.password_hash = hash_password(password)
            changed.append("password")  # hanya nama field, bukan nilainya
        if changed:
            _audit(session, actor, "user_updated", user.id, {"fields": changed})
        session.commit()
        return user
    except Exception:
        session.rollback()
        raise
