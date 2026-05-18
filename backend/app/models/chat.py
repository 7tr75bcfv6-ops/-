from datetime import datetime
from typing import Optional, TYPE_CHECKING

from pydantic import BaseModel, Field
from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, ORMModel

if TYPE_CHECKING:
    from app.models.customer import Customer
    from app.models.session import Session


class Chat(Base):
    """对话模型：客户拜访过程中的问答记录。"""

    __tablename__ = "chats"

    tenant_id: Mapped[str] = mapped_column(String(36), default="default-tenant", index=True, nullable=False)
    session_id: Mapped[str] = mapped_column(String(36), ForeignKey("sessions.id"), index=True, nullable=False)
    customer_id: Mapped[str] = mapped_column(String(36), ForeignKey("customers.id"), index=True, nullable=False)
    role: Mapped[str] = mapped_column(String(24), index=True, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    message_type: Mapped[str] = mapped_column(String(40), default="text", nullable=False)
    intent: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    confidence: Mapped[Optional[float]] = mapped_column(nullable=True)
    references_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    session: Mapped["Session"] = relationship("Session", back_populates="chats")
    customer: Mapped["Customer"] = relationship("Customer", back_populates="chats")


# Backward-compatible alias for existing services.
ChatMessage = Chat


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    session_id: str = Field(default="default", max_length=80)
    customer_id: Optional[str] = Field(default=None, max_length=80)
    tenant_id: Optional[str] = Field(default=None, max_length=80)
    stream: bool = False


class ChatResponse(BaseModel):
    answer: str
    references: list[str]
    session_id: str
    mode: str
    question_type: Optional[str] = None
    confidence: Optional[float] = None
    confidence_threshold: Optional[float] = None
    strategy: Optional[str] = None
    redirect: Optional[str] = None
    suggested_actions: list[str] = Field(default_factory=list)


class ChatMessageRead(ORMModel, BaseModel):
    id: str
    tenant_id: str = "default-tenant"
    session_id: str
    role: str
    content: str
    customer_id: str
    created_at: datetime


class ChatHistoryResponse(BaseModel):
    session_id: str
    messages: list[ChatMessageRead]
