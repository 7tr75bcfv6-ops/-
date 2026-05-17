from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.chat import Chat
from app.models.knowledge import Knowledge
from app.models.presentation import Presentation
from app.models.session import AnalyticsResponse


class AnalyticsService:
    def __init__(self, db: Session):
        self.db = db

    def overview(self) -> AnalyticsResponse:
        total_messages = self.db.scalar(select(func.count(Chat.id))) or 0
        total_documents = self.db.scalar(select(func.count(Knowledge.id))) or 0
        active_presentations = (
            self.db.scalar(select(func.count(Presentation.id)).where(Presentation.status == "running")) or 0
        )
        questions = self.db.scalars(
            select(Chat.content)
            .where(Chat.role == "user")
            .order_by(Chat.created_at.desc())
            .limit(5)
        ).all()
        return AnalyticsResponse(
            total_messages=total_messages,
            total_knowledge_documents=total_documents,
            active_presentations=active_presentations,
            top_questions=list(questions),
        )
