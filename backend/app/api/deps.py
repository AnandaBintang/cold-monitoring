from typing import Annotated, Callable

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.db import get_session
from app.models import User
from app.services import auth


# auto_error=False: kegagalan dipetakan ke 401 berpesan umum oleh dependency di bawah.
bearer_scheme = HTTPBearer(auto_error=False, description="Token dari POST /auth/login")


def get_current_user(
    session: Annotated[Session, Depends(get_session)],
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)] = None,
) -> User:
    try:
        return auth.get_user_by_token(session, credentials.credentials if credentials else None)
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
