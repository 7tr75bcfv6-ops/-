from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field
from sqlalchemy import DateTime, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, ORMModel


UserRole = str


class Tenant(Base):
    """企业/团队租户。"""

    __tablename__ = "tenants"

    name: Mapped[str] = mapped_column(String(160), index=True, nullable=False)
    slug: Mapped[str] = mapped_column(String(120), unique=True, index=True, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="trial", index=True, nullable=False)
    trial_ends_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    metadata_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)


class User(Base):
    """登录账号。"""

    __tablename__ = "users"
    __table_args__ = (UniqueConstraint("tenant_id", "email", name="uq_users_tenant_email"),)

    tenant_id: Mapped[str] = mapped_column(String(36), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    email: Mapped[str] = mapped_column(String(160), index=True, nullable=False)
    phone: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    role: Mapped[UserRole] = mapped_column(String(32), default="sales", index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(240), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="active", index=True, nullable=False)
    last_login_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)


class TenantRead(ORMModel, BaseModel):
    id: str
    name: str
    slug: str
    status: str
    trial_ends_at: Optional[datetime]


class TenantUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=160)


class UserRead(ORMModel, BaseModel):
    id: str
    tenant_id: str
    name: str
    email: str
    phone: Optional[str]
    role: UserRole
    status: str


class RegisterRequest(BaseModel):
    tenant_name: str = Field(min_length=2, max_length=160)
    name: str = Field(min_length=1, max_length=80)
    email: str = Field(min_length=3, max_length=160, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    phone: Optional[str] = Field(default=None, max_length=40)
    password: str = Field(min_length=6, max_length=80)


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=160, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    password: str = Field(min_length=1, max_length=80)


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    tenant: TenantRead
    user: UserRead
