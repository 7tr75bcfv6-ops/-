from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


class RagReference(BaseModel):
    chunk_id: str
    document_title: str
    score: float
    preview: str


class ChatRequest(BaseModel):
    session_id: str = "demo-session"
    question: str = Field(min_length=1, max_length=2000)
    customer_id: Optional[str] = None
    mode: str = "hybrid"


class ChatStreamEvent(BaseModel):
    type: str
    content: str
    references: list[RagReference] = []


class DocumentUploadResponse(BaseModel):
    document_id: str
    title: str
    chunks: int
    sync_status: str


class MeetingStartRequest(BaseModel):
    title: str = "售前沟通会议"
    customer_id: Optional[str] = None


class MeetingResponse(BaseModel):
    meeting_id: str
    status: str
    title: str


class MeetingSummary(BaseModel):
    meeting_id: str
    summary: str
    action_items: list[str]
    risks: list[str]
    customer_focus: list[str]


class InsightResponse(BaseModel):
    customer_id: str
    pain_points: list[str]
    opportunities: list[str]
    lead_score: int
    recommended_actions: list[str]


class PresentationState(BaseModel):
    deck_id: str
    page: int
    title: str
    script: str
    avatar_action: str


class SpeechTextRequest(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    voice: str = "xiaoyan"


class SpeechTextResponse(BaseModel):
    audio_url: Optional[str]
    subtitle: str
    mode: str
