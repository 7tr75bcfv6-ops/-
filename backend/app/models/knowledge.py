from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field
from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, ORMModel


class Knowledge(Base):
    """知识库模型：企业知识条目。"""

    __tablename__ = "knowledge"

    tenant_id: Mapped[str] = mapped_column(String(36), default="default-tenant", index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(160), index=True, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[Optional[str]] = mapped_column(String(80), index=True, nullable=True)
    tags: Mapped[Optional[str]] = mapped_column(String(300), nullable=True)
    source_type: Mapped[str] = mapped_column(String(40), default="manual", nullable=False)
    file_path: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="active", index=True, nullable=False)
    vector_namespace: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    metadata_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)

    chunks: Mapped[List["KnowledgeChunk"]] = relationship(
        "KnowledgeChunk",
        back_populates="knowledge",
        cascade="all, delete-orphan",
    )


class KnowledgeChunk(Base):
    """知识分块模型：用于 RAG 和向量索引。"""

    __tablename__ = "knowledge_chunks_v2"

    knowledge_id: Mapped[str] = mapped_column(String(36), ForeignKey("knowledge.id"), index=True, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    chunk_index: Mapped[int] = mapped_column(default=0, nullable=False)
    vector_id: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    token_count: Mapped[int] = mapped_column(default=0, nullable=False)
    metadata_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    knowledge: Mapped["Knowledge"] = relationship("Knowledge", back_populates="chunks")


# Backward-compatible aliases for existing services.
KnowledgeDocument = Knowledge


class KnowledgeCreate(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    content: str = Field(min_length=1, max_length=20000)
    source_type: str = "manual"


class KnowledgeRead(ORMModel, BaseModel):
    id: str
    title: str
    source_type: str
    content: str
    file_path: Optional[str]
    created_at: datetime


class KnowledgeSearchResult(BaseModel):
    document_id: str
    title: str
    content: str
    score: float


class KnowledgeUploadResponse(BaseModel):
    document_id: str
    title: str
    chunks: int
    status: str
