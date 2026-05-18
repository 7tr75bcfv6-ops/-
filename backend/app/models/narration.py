from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field
from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, ORMModel


class PresentationDeck(Base):
    """Uploaded PPT/PDF deck bound to a tenant visit session."""

    __tablename__ = "presentation_decks"

    tenant_id: Mapped[str] = mapped_column(String(36), index=True, nullable=False)
    session_id: Mapped[str] = mapped_column(String(36), ForeignKey("sessions.id"), index=True, nullable=False)
    customer_id: Mapped[str] = mapped_column(String(36), ForeignKey("customers.id"), index=True, nullable=False)
    owner_id: Mapped[Optional[str]] = mapped_column(String(36), index=True, nullable=True)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    original_url: Mapped[str] = mapped_column(String(500), nullable=False)
    pdf_url: Mapped[str] = mapped_column(String(500), nullable=False)
    total_slides: Mapped[int] = mapped_column(default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="converted", index=True, nullable=False)
    slides_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    metadata_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)


class NarrationPlan(Base):
    """Human-reviewable commercial narration plan generated from a deck."""

    __tablename__ = "narration_plans"

    tenant_id: Mapped[str] = mapped_column(String(36), index=True, nullable=False)
    session_id: Mapped[str] = mapped_column(String(36), ForeignKey("sessions.id"), index=True, nullable=False)
    customer_id: Mapped[str] = mapped_column(String(36), ForeignKey("customers.id"), index=True, nullable=False)
    deck_id: Mapped[str] = mapped_column(String(36), ForeignKey("presentation_decks.id"), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(160), default="智能宣讲方案", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="draft", index=True, nullable=False)
    voice_style_id: Mapped[str] = mapped_column(String(64), default="professional_consultant", nullable=False)
    current_segment_index: Mapped[int] = mapped_column(default=0, nullable=False)
    plan_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    approved_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    metadata_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)


class AvatarRenderJob(Base):
    """Provider render job for a narration plan.

    The first commercial-loop implementation uses a mock provider but keeps
    the same persistence shape for later vendor integration.
    """

    __tablename__ = "avatar_render_jobs"

    tenant_id: Mapped[str] = mapped_column(String(36), index=True, nullable=False)
    session_id: Mapped[str] = mapped_column(String(36), ForeignKey("sessions.id"), index=True, nullable=False)
    plan_id: Mapped[str] = mapped_column(String(36), ForeignKey("narration_plans.id"), index=True, nullable=False)
    provider: Mapped[str] = mapped_column(String(64), default="mock", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="queued", index=True, nullable=False)
    voice_style_id: Mapped[str] = mapped_column(String(64), default="professional_consultant", nullable=False)
    assets_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)


class PlaybackSessionState(Base):
    """Current playback state for a visit session."""

    __tablename__ = "playback_session_states"

    tenant_id: Mapped[str] = mapped_column(String(36), index=True, nullable=False)
    session_id: Mapped[str] = mapped_column(String(36), ForeignKey("sessions.id"), unique=True, index=True, nullable=False)
    plan_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("narration_plans.id"), index=True, nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="ready", index=True, nullable=False)
    slide_index: Mapped[int] = mapped_column(default=1, nullable=False)
    segment_index: Mapped[int] = mapped_column(default=0, nullable=False)
    interrupted_question: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    last_event: Mapped[str] = mapped_column(String(64), default="created", nullable=False)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    paused_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    metadata_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)


class PlaybackEvent(Base):
    """Immutable playback event log."""

    __tablename__ = "playback_events"

    tenant_id: Mapped[str] = mapped_column(String(36), index=True, nullable=False)
    session_id: Mapped[str] = mapped_column(String(36), ForeignKey("sessions.id"), index=True, nullable=False)
    plan_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("narration_plans.id"), index=True, nullable=True)
    event_type: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    slide_index: Mapped[int] = mapped_column(default=1, nullable=False)
    segment_index: Mapped[int] = mapped_column(default=0, nullable=False)
    payload_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)


class NarrationCue(BaseModel):
    type: str = Field(default="emphasis", max_length=40)
    offset_seconds: int = Field(default=0, ge=0)
    text: str = Field(default="", max_length=500)
    intensity: str = Field(default="normal", max_length=40)


class NarrationSegment(BaseModel):
    id: str
    index: int = Field(ge=1)
    slide_index: int = Field(ge=1)
    title: str
    script: str
    transition: str = ""
    emphasis: List[str] = Field(default_factory=list)
    interaction_question: str = ""
    duration_seconds: int = Field(default=45, ge=5, le=300)
    avatar_action: str = Field(default="speaking", max_length=40)
    cues: List[NarrationCue] = Field(default_factory=list)


class NarrationPlanDocument(BaseModel):
    opening: str
    closing: str
    segments: List[NarrationSegment]
    generated_by: str = "fallback"


class PresentationDeckRead(ORMModel, BaseModel):
    id: str
    tenant_id: str
    session_id: str
    customer_id: str
    title: str
    original_url: str
    pdf_url: str
    total_slides: int
    status: str
    slides: List[Dict[str, Any]]


class NarrationPlanRead(ORMModel, BaseModel):
    id: str
    tenant_id: str
    session_id: str
    customer_id: str
    deck_id: str
    title: str
    status: str
    voice_style_id: str
    current_segment_index: int
    plan: Dict[str, Any]
    approved_at: Optional[datetime]


class NarrationGenerateRequest(BaseModel):
    session_id: Optional[str] = None
    customer_id: Optional[str] = None
    voice_style_id: str = Field(default="professional_consultant", max_length=64)


class NarrationPlanUpdate(BaseModel):
    title: Optional[str] = Field(default=None, max_length=160)
    voice_style_id: Optional[str] = Field(default=None, max_length=64)
    plan: Optional[Dict[str, Any]] = None


class NarrationApproveRequest(BaseModel):
    voice_style_id: Optional[str] = Field(default=None, max_length=64)


class AvatarRenderJobRead(ORMModel, BaseModel):
    id: str
    tenant_id: str
    session_id: str
    plan_id: str
    provider: str
    status: str
    voice_style_id: str
    assets: List[Dict[str, Any]]
    error_message: Optional[str]
    completed_at: Optional[datetime]


class NarrationApprovalResponse(BaseModel):
    plan: NarrationPlanRead
    render_job: AvatarRenderJobRead


class PlaybackActionRequest(BaseModel):
    plan_id: Optional[str] = None
    question: Optional[str] = Field(default=None, max_length=2000)
    slide_index: Optional[int] = Field(default=None, ge=1)
    segment_index: Optional[int] = Field(default=None, ge=0)
    payload: Dict[str, Any] = Field(default_factory=dict)


class PlaybackStateRead(ORMModel, BaseModel):
    id: str
    tenant_id: str
    session_id: str
    plan_id: Optional[str]
    status: str
    slide_index: int
    segment_index: int
    interrupted_question: Optional[str]
    last_event: str
    started_at: Optional[datetime]
    paused_at: Optional[datetime]
    completed_at: Optional[datetime]
