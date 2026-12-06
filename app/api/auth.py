from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db import get_session
from app.schemas.auth import LoginRequest, LoginResponse, UserOut
from app.services import auth

router = APIRouter()


@router.post("/auth/login", response_model=LoginResponse)
def login(payload: LoginRequest, session: Annotated[Session, Depends(get_session)]):
    try:
        token, row, user = auth.login(session, payload.username, payload.password)
    except auth.AuthError:
        raise HTTPException(401, "Username atau kata sandi salah.")
    return LoginResponse(
        access_token=token, expires_at=row.expires_at,
        user=UserOut(id=user.id, username=user.username, full_name=user.full_name, role=user.role))
