from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field
from app.schemas.common import UtcDatetime

Role = Literal["ADMINISTRATOR", "OPERATOR", "MANAJER"]


class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=50, pattern=r"^[A-Za-z0-9._-]+$")
    full_name: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=8, max_length=200)
    role: Role


class UserUpdate(BaseModel):
    """Semua field opsional; yang tidak dikirim tidak diubah. Username tidak dapat diubah."""
    full_name: str | None = Field(default=None, min_length=1, max_length=100)
    password: str | None = Field(default=None, min_length=8, max_length=200)
    role: Role | None = None
    is_active: bool | None = None


class UserDetail(BaseModel):
    id: int
    username: str
    full_name: str
    role: str
    is_active: bool
    created_at: UtcDatetime
