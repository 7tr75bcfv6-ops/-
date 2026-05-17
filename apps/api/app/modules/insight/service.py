from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.entities import Insight
from app.models.schemas import InsightResponse


class InsightService:
    def __init__(self, db: Session):
        self.db = db

    def get_or_create(self, customer_id: str) -> InsightResponse:
        insight = self.db.scalar(select(Insight).where(Insight.customer_id == customer_id))
        if not insight:
            insight = Insight(
                customer_id=customer_id,
                pain_points="售前资料分散;客户问题响应慢;会议结论难沉淀",
                opportunities="用数字人统一宣讲口径;用知识库提升问答准确率;用纪要自动生成跟进动作",
                lead_score=72,
                recommended_actions="补充行业案例;安排技术验证;确认预算窗口",
            )
            self.db.add(insight)
            self.db.commit()
            self.db.refresh(insight)

        return InsightResponse(
            customer_id=customer_id,
            pain_points=self._split(insight.pain_points),
            opportunities=self._split(insight.opportunities),
            lead_score=insight.lead_score,
            recommended_actions=self._split(insight.recommended_actions),
        )

    def _split(self, value: str) -> list[str]:
        return [item for item in value.split(";") if item]

