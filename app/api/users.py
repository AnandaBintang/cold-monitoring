from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import require_role
from app.db import get_session
from app.models import User
from app.schemas.users import UserCreate, UserDetail, UserUpdate
from app.services import users

router = APIRouter(prefix="/users")
Admin = Annotated[User, Depends(require_role("ADMINISTRATOR"))]
Db = Annotated[Session, Depends(get_session)]


def _out(user: User) -> UserDetail:
    return UserDetail(id=user.id, username=user.username, full_name=user.full_name,
                      role=user.role, is_active=user.is_active, created_at=user.created_at)


@router.get("", response_model=list[UserDetail])
def list_users(admin: Admin, session: Db):
    return [_out(u) for u in users.list_users(session)]


@router.post("", response_model=UserDetail, status_code=201)
def create_user(payload: UserCreate, admin: Admin, session: Db):
    try:
        user = users.create_user(session, admin, payload.username, payload.full_name,
                                 payload.password, payload.role)
    except users.DuplicateUsername:
        raise HTTPException(409, "Username sudah dipakai.")
    return _out(user)


@router.get("/{user_id}", response_model=UserDetail)
def get_user(user_id: int, admin: Admin, session: Db):
    try:
        return _out(users.get_user(session, user_id))
    except users.UserNotFound:
        raise HTTPException(404, "Pengguna tidak ditemukan.")


@router.put("/{user_id}", response_model=UserDetail)
def update_user(user_id: int, payload: UserUpdate, admin: Admin, session: Db):
    try:
        user = users.update_user(session, admin, user_id,
                                 **payload.model_dump(exclude_unset=True, exclude_none=True))
    except users.UserNotFound:
        raise HTTPException(404, "Pengguna tidak ditemukan.")
    except users.LastAdministrator:
        raise HTTPException(409, "Administrator aktif terakhir tidak boleh dinonaktifkan atau diturunkan perannya.")
    return _out(user)
