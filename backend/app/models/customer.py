from datetime import datetime
from typing import List, Optional, TYPE_CHECKING

from pydantic import BaseModel, Field
from sqlalchemy import String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.base import ORMModel

if TYPE_CHECKING:
    from app.models.chat import Chat
    from app.models.presentation import Presentation
    from app.models.session import AnalyticsReport, Session


class Customer(Base):
    """客户档案模型。"""

    __tablename__ = "customers"

    tenant_id: Mapped[str] = mapped_column(String(36), default="default-tenant", index=True, nullable=False)
    owner_id: Mapped[Optional[str]] = mapped_column(String(36), index=True, nullable=True)
    name: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    company: Mapped[str] = mapped_column(String(160), index=True, nullable=False)
    industry: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    contact_name: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    contact_title: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    phone: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    email: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    region: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    source: Mapped[str] = mapped_column(String(60), default="manual", nullable=False)
    stage: Mapped[str] = mapped_column(String(40), default="new", index=True, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    demand_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)

    sessions: Mapped[List["Session"]] = relationship(
        "Session",
        back_populates="customer",
        cascade="all, delete-orphan",
    )
    chats: Mapped[List["Chat"]] = relationship("Chat", back_populates="customer")
    presentations: Mapped[List["Presentation"]] = relationship("Presentation", back_populates="customer")
    analytics_reports: Mapped[List["AnalyticsReport"]] = relationship(
        "AnalyticsReport",
        back_populates="customer",
        cascade="all, delete-orphan",
    )


class CustomerCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    company: str = Field(min_length=1, max_length=160)
    industry: Optional[str] = Field(default=None, max_length=120)
    contact_name: Optional[str] = Field(default=None, max_length=80)
    contact_title: Optional[str] = Field(default=None, max_length=80)
    phone: Optional[str] = Field(default=None, max_length=40)
    email: Optional[str] = Field(default=None, max_length=160)
    region: Optional[str] = Field(default=None, max_length=120)
    stage: str = Field(default="new", max_length=40)
    demand_summary: Optional[str] = Field(default=None, max_length=2000)
    notes: Optional[str] = Field(default=None, max_length=4000)


class CustomerUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    company: Optional[str] = Field(default=None, min_length=1, max_length=160)
    industry: Optional[str] = Field(default=None, max_length=120)
    contact_name: Optional[str] = Field(default=None, max_length=80)
    contact_title: Optional[str] = Field(default=None, max_length=80)
    phone: Optional[str] = Field(default=None, max_length=40)
    email: Optional[str] = Field(default=None, max_length=160)
    region: Optional[str] = Field(default=None, max_length=120)
    stage: Optional[str] = Field(default=None, max_length=40)
    demand_summary: Optional[str] = Field(default=None, max_length=2000)
    notes: Optional[str] = Field(default=None, max_length=4000)


class CustomerRead(ORMModel, BaseModel):
    id: str
    tenant_id: str
    owner_id: Optional[str]
    name: str
    company: str
    industry: Optional[str]
    contact_name: Optional[str]
    contact_title: Optional[str]
    phone: Optional[str]
    email: Optional[str]
    region: Optional[str]
    stage: str
    demand_summary: Optional[str]
    notes: Optional[str]
    created_at: datetime
    updated_at: datetime
