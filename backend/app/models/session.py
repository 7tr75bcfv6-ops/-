from datetime import datetime
from typing import List, Optional, TYPE_CHECKING

from pydantic import BaseModel, Field
from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, ORMModel

if TYPE_CHECKING:
    from app.models.chat import Chat
    from app.models.customer import Customer
    from app.models.presentation import Presentation


class Session(Base):
    """会话模型：一次客户拜访的全过程。"""

    __tablename__ = "sessions"

    tenant_id: Mapped[str] = mapped_column(String(36), default="default-tenant", index=True, nullable=False)
    owner_id: Mapped[Optional[str]] = mapped_column(String(36), index=True, nullable=True)
    customer_id: Mapped[str] = mapped_column(String(36), ForeignKey("customers.id"), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(160), default="客户拜访会话", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="active", index=True, nullable=False)
    visit_type: Mapped[str] = mapped_column(String(40), default="onsite", nullable=False)
    start_time: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    end_time: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    location: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)

    customer: Mapped["Customer"] = relationship("Customer", back_populates="sessions")
    chats: Mapped[List["Chat"]] = relationship(
        "Chat",
        back_populates="session",
        cascade="all, delete-orphan",
    )
    presentation: Mapped[Optional["Presentation"]] = relationship(
        "Presentation",
        back_populates="session",
        uselist=False,
        cascade="all, delete-orphan",
    )
    analytics_reports: Mapped[List["AnalyticsReport"]] = relationship(
        "AnalyticsReport",
        back_populates="session",
        cascade="all, delete-orphan",
    )


class AnalyticsReport(Base):
    """分析报告模型：客户洞察和拜访总结数据。"""

    __tablename__ = "analytics_reports"

    tenant_id: Mapped[str] = mapped_column(String(36), default="default-tenant", index=True, nullable=False)
    session_id: Mapped[str] = mapped_column(String(36), ForeignKey("sessions.id"), index=True, nullable=False)
    customer_id: Mapped[str] = mapped_column(String(36), ForeignKey("customers.id"), index=True, nullable=False)
    report_type: Mapped[str] = mapped_column(String(40), default="visit_insight", nullable=False)
    lead_score: Mapped[int] = mapped_column(default=0, nullable=False)
    pain_points_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    opportunities_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    risks_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    action_items_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    session: Mapped["Session"] = relationship("Session", back_populates="analytics_reports")
    customer: Mapped["Customer"] = relationship("Customer", back_populates="analytics_reports")


class PresentationStartRequest(BaseModel):
    session_id: str = Field(default="default-presentation", max_length=80)
    topic: str = Field(default="智售通产品宣讲", max_length=160)
    start_slide: int = Field(default=1, ge=1)


class SessionCreate(BaseModel):
    customer_id: str
    title: str = Field(default="客户拜访会话", max_length=160)
    visit_type: str = Field(default="onsite", max_length=40)
    location: Optional[str] = Field(default=None, max_length=160)


class SessionEndRequest(BaseModel):
    extra_notes: str = Field(default="", max_length=6000)


class AnalyticsResponse(BaseModel):
    total_messages: int
    total_knowledge_documents: int
    active_presentations: int
    top_questions: list[str]


class SessionRead(ORMModel, BaseModel):
    id: str
    tenant_id: str
    customer_id: str
    owner_id: Optional[str]
    title: str
    status: str
    visit_type: str
    start_time: datetime
    end_time: Optional[datetime]
    location: Optional[str]
    summary: Optional[str]
