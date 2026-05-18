from __future__ import annotations

from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.chat import Chat
from app.models.knowledge import Knowledge
from app.models.presentation import Presentation
from app.models.session import AnalyticsResponse


class AnalyticsService:
    def __init__(self, db: Session):
        self.db = db

    def overview(self, tenant_id: Optional[str] = None) -> AnalyticsResponse:
        chat_count = select(func.count(Chat.id))
        knowledge_count = select(func.count(Knowledge.id))
        presentation_count = select(func.count(Presentation.id)).where(Presentation.status == "running")
        question_stmt = select(Chat.content).where(Chat.role == "user")
        if tenant_id:
            chat_count = chat_count.where(Chat.tenant_id == tenant_id)
            knowledge_count = knowledge_count.where(Knowledge.tenant_id == tenant_id)
            presentation_count = presentation_count.where(Presentation.tenant_id == tenant_id)
            question_stmt = question_stmt.where(Chat.tenant_id == tenant_id)
        total_messages = self.db.scalar(chat_count) or 0
        total_documents = self.db.scalar(knowledge_count) or 0
        active_presentations = (
            self.db.scalar(presentation_count) or 0
        )
        questions = self.db.scalars(
            question_stmt.order_by(Chat.created_at.desc()).limit(5)
        ).all()
        return AnalyticsResponse(
            total_messages=total_messages,
            total_knowledge_documents=total_documents,
            active_presentations=active_presentations,
            top_questions=list(questions),
        )
