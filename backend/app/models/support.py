from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field
from sqlalchemy import DateTime, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, ORMModel


class SupportRoom(Base):
    """远程支援音视频房间。"""

    __tablename__ = "support_rooms"

    tenant_id: Mapped[str] = mapped_column(String(36), index=True, nullable=False)
    session_id: Mapped[str] = mapped_column(String(36), index=True, nullable=False)
    customer_id: Mapped[str] = mapped_column(String(36), index=True, nullable=False)
    requester_id: Mapped[str] = mapped_column(String(36), index=True, nullable=False)
    expert_id: Mapped[Optional[str]] = mapped_column(String(36), index=True, nullable=True)
    topic: Mapped[str] = mapped_column(String(160), default="远程支援", nullable=False)
    question: Mapped[str] = mapped_column(Text, default="", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="waiting", index=True, nullable=False)
    priority: Mapped[str] = mapped_column(String(32), default="normal", nullable=False)
    ice_servers_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    ended_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    metadata_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)


class SupportRoomCreate(BaseModel):
    session_id: str
    question: str = Field(default="", max_length=2000)
    topic: str = Field(default="远程支援", max_length=160)
    expert_id: Optional[str] = None
    priority: str = Field(default="normal", max_length=32)


class SupportRoomUpdate(BaseModel):
    status: str = Field(max_length=32)


class SupportRoomRead(ORMModel, BaseModel):
    id: str
    tenant_id: str
    session_id: str
    customer_id: str
    requester_id: str
    expert_id: Optional[str]
    topic: str
    question: str
    status: str
    priority: str
    ice_servers_json: str
    started_at: Optional[datetime]
    ended_at: Optional[datetime]
    created_at: datetime
