from datetime import datetime
from typing import Optional, TYPE_CHECKING

from pydantic import BaseModel
from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, ORMModel

if TYPE_CHECKING:
    from app.models.customer import Customer
    from app.models.session import Session


class Presentation(Base):
    """宣讲模型：一次会话中的数字人宣讲记录。"""

    __tablename__ = "presentations"

    session_id: Mapped[str] = mapped_column(String(36), ForeignKey("sessions.id"), unique=True, index=True, nullable=False)
    customer_id: Mapped[str] = mapped_column(String(36), ForeignKey("customers.id"), index=True, nullable=False)
    topic: Mapped[str] = mapped_column(String(160), default="智售通产品宣讲", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="running", index=True, nullable=False)
    current_slide: Mapped[int] = mapped_column(default=1, nullable=False)
    total_slides: Mapped[int] = mapped_column(default=1, nullable=False)
    script: Mapped[str] = mapped_column(Text, default="", nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    stopped_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    duration_seconds: Mapped[int] = mapped_column(default=0, nullable=False)
    metadata_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)

    session: Mapped["Session"] = relationship("Session", back_populates="presentation")
    customer: Mapped["Customer"] = relationship("Customer", back_populates="presentations")


# Backward-compatible alias for existing APIs.
PresentationSession = Presentation


class PresentationState(ORMModel, BaseModel):
    session_id: str
    topic: str
    status: str
    current_slide: int
    script: str

