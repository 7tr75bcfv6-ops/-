from datetime import datetime
from uuid import uuid4

from pydantic import ConfigDict
from sqlalchemy import DateTime, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def generate_uuid() -> str:
    return str(uuid4())


class Base(DeclarativeBase):
    """所有 ORM 模型的基础类，提供 UUID 主键和审计时间。"""

    __abstract__ = True

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
        nullable=False,
    )


class ORMModel:
    """Pydantic response model mixin for SQLAlchemy objects."""

    model_config = ConfigDict(from_attributes=True)

