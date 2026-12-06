"""M1: login dan verifikasi token sesi (keputusan A-10).

Token berupa string acak buram. Server hanya menyimpan hash SHA-256-nya di
`user_sessions`, sehingga kebocoran database tidak membocorkan token yang masih berlaku.
"""
import json
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import config
from app.models import AuditLog, User, UserSession
from app.security import hash_credential, hash_password, new_token, verify_password

# Dibandingkan bila username tidak ada, supaya waktu respons tidak membedakan
# username yang valid dari yang tidak.
_DUMMY_PASSWORD_HASH = hash_password("dummy-password")


class AuthError(Exception):
    """Kredensial atau token tidak valid. Pesan ke klien selalu umum."""


class ForbiddenError(Exception):
    """Pengguna dikenal tetapi perannya tidak berhak."""


def _audit(session: Session, action: str, user_id: int | None, entity_id: str | None,
           detail: dict | None = None):
    session.add(AuditLog(
        user_id=user_id, actor_type="USER", action=action, entity="user",
        entity_id=(entity_id or "")[:64] or None,
        detail=json.dumps(detail) if detail else None,
    ))


def login(session: Session, username: str, password: str) -> tuple[str, UserSession, User]:
    user = session.scalar(select(User).where(User.username == username))
    ok = verify_password(password, user.password_hash if user else _DUMMY_PASSWORD_HASH)
    if user is None or not ok or not user.is_active:
        reason = ("unknown_user" if user is None else
                  "inactive" if not user.is_active and ok else "bad_password")
        _audit(session, "login_failed", user.id if user else None, username, {"reason": reason})
        session.commit()
        raise AuthError()

    token = new_token()
    now = datetime.now(timezone.utc)
    row = UserSession(
        token_hash=hash_credential(token), user_id=user.id, created_at=now,
        expires_at=now + timedelta(hours=config.TOKEN_TTL_HOURS))
    session.add(row)
    _audit(session, "login_success", user.id, username)
    session.commit()
    return token, row, user


def get_user_by_token(session: Session, token: str | None) -> User:
    """Hanya membaca. Token kedaluwarsa atau pengguna nonaktif sama dengan tidak terautentikasi."""
    if not token:
        raise AuthError()
    now = datetime.now(timezone.utc)
    user = session.scalar(
        select(User).join(UserSession, UserSession.user_id == User.id)
        .where(UserSession.token_hash == hash_credential(token),
               UserSession.expires_at > now, User.is_active.is_(True)))
    if user is None:
        raise AuthError()
    return user


def check_role(user: User, roles: tuple[str, ...]) -> None:
    if user.role not in roles:
        raise ForbiddenError()
