from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy.orm import Session

from app.models.entities import ActionItem, Meeting
from app.models.schemas import MeetingStartRequest, MeetingSummary


class MeetingService:
    def __init__(self, db: Session):
        self.db = db

    def start(self, request: MeetingStartRequest) -> Meeting:
        meeting = Meeting(title=request.title, customer_id=request.customer_id, status="active")
        self.db.add(meeting)
        self.db.commit()
        self.db.refresh(meeting)
        return meeting

    def stop(self, meeting_id: str) -> Optional[Meeting]:
        meeting = self.db.get(Meeting, meeting_id)
        if not meeting:
            return None
        meeting.status = "ended"
        meeting.ended_at = datetime.utcnow()
        self.db.commit()
        self.db.refresh(meeting)
        return meeting

    def summarize(self, meeting_id: str) -> Optional[MeetingSummary]:
        meeting = self.db.get(Meeting, meeting_id)
        if not meeting:
            return None

        summary = meeting.summary or "本次会议围绕客户现状、核心痛点、方案匹配度和下一步推进计划展开。"
        action_items = [
            "整理客户业务流程和现有系统清单",
            "输出针对性解决方案与报价边界",
            "约定下一次技术交流时间",
        ]
        for title in action_items:
            self.db.add(ActionItem(meeting_id=meeting_id, title=title))
        meeting.summary = summary
        self.db.commit()

        return MeetingSummary(
            meeting_id=meeting_id,
            summary=summary,
            action_items=action_items,
            risks=["客户预算和决策链仍需确认", "需要补充竞品替换成本评估"],
            customer_focus=["上线周期", "数据安全", "与现有系统集成"],
        )
