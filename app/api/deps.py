from typing import Annotated, Callable

from fastapi import Depends, Header, HTTPException
from sqlalchemy.orm import Session

from app.db import get_session
from app.models import User
from app.services import auth


def _bearer(authorization: str | None) -> str | None:
    if not authorization:
        return None
    scheme, _, value = authorization.partition(" ")
    return value.strip() if scheme.lower() == "bearer" else None


def get_current_user(
    session: Annotated[Session, Depends(get_session)],
    authorization: Annotated[str | None, Header()] = None,
) -> User:
    try:
        return auth.get_user_by_token(session, _bearer(authorization))
    except auth.AuthError:
        raise HTTPException(401, "Autentikasi gagal.", headers={"WWW-Authenticate": "Bearer"})


def require_role(*roles: str) -> Callable[..., User]:
    def dependency(user: Annotated[User, Depends(get_current_user)]) -> User:
        try:
            auth.check_role(user, roles)
        except auth.ForbiddenError:
            raise HTTPException(403, "Peran Anda tidak berhak mengakses sumber daya ini.")
        return user
    return dependency
