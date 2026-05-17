from typing import List, Optional, TYPE_CHECKING

from sqlalchemy import String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.chat import Chat
    from app.models.presentation import Presentation
    from app.models.session import AnalyticsReport, Session


class Customer(Base):
    """客户档案模型。"""

    __tablename__ = "customers"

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

