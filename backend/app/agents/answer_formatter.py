from __future__ import annotations

from dataclasses import dataclass, field
from typing import List

from app.agents.confidence_evaluator import ConfidenceResult
from app.agents.question_classifier import QuestionClassification
from app.models.knowledge import KnowledgeSearchResult


@dataclass(frozen=True)
class FormattedAnswer:
    answer: str
    redirect: str | None
    suggested_actions: List[str] = field(default_factory=list)


class AnswerFormatter:
    """将原始回答包装成适合售前数字人的最终话术。"""

    def format(
        self,
        raw_answer: str,
        classification: QuestionClassification,
        confidence: ConfidenceResult,
        references: List[KnowledgeSearchResult],
    ) -> FormattedAnswer:
        if classification.question_type == "price":
            return self._price_answer(raw_answer, classification, confidence, references)

        if not confidence.is_confident or classification.question_type == "unknown":
            return self._uncertain_answer(classification, confidence)

        answer = self._compose_confident_answer(raw_answer, classification, references)
        return FormattedAnswer(
            answer=answer,
            redirect=None,
            suggested_actions=self._suggested_actions(classification.question_type),
        )

    def _compose_confident_answer(
        self,
        raw_answer: str,
        classification: QuestionClassification,
        references: List[KnowledgeSearchResult],
    ) -> str:
        body = self._clean_answer(raw_answer)
        prefix = self._prefix(classification.question_type)
        reference_line = self._reference_line(references)
        action_line = self._action_line(classification.question_type)
        return f"{prefix}{body}{reference_line}{action_line}".strip()

    def _price_answer(
        self,
        raw_answer: str,
        classification: QuestionClassification,
        confidence: ConfidenceResult,
        references: List[KnowledgeSearchResult],
    ) -> FormattedAnswer:
        redirect = classification.redirect or "这个问题涉及具体商务细节，请我们的销售经理为您详细解答"
        base_answer = self._clean_answer(raw_answer)
        if not base_answer:
            base_answer = (
                "智售通的费用通常会受部署方式、知识库规模、语音和数字人调用量、"
                "以及是否需要私有化集成等因素影响。"
            )

        answer = (
            f"{base_answer}{self._reference_line(references)}\n\n"
            f"{redirect}。我可以先帮您记录预算范围、预计使用人数和上线周期，"
            "这样销售经理后续能给出更贴近您场景的报价方案。"
        )
        actions = ["记录预算范围", "转交销售经理", "安排报价沟通"]
        if confidence.score < confidence.threshold:
            actions.append("补充商务政策")
        return FormattedAnswer(answer=answer.strip(), redirect=redirect, suggested_actions=actions)

    def _uncertain_answer(
        self,
        classification: QuestionClassification,
        confidence: ConfidenceResult,
    ) -> FormattedAnswer:
        template = classification.template or "这个问题我需要确认一下，稍后给您详细解答"
        reasons = "；".join(confidence.reasons[:3])
        reason_line = f"\n\n为了避免给您不准确的信息，我会把它标记为待跟进。当前判断依据：{reasons}。" if reasons else ""
        answer = f"{template}。{reason_line}\n\n我也可以先请人工客服或产品同事介入确认。"
        return FormattedAnswer(
            answer=answer.strip(),
            redirect=template,
            suggested_actions=["标记待跟进", "转人工确认", "补充知识库"],
        )

    def _clean_answer(self, raw_answer: str) -> str:
        answer = (raw_answer or "").strip()
        if answer.startswith("这是智售通本地降级回答"):
            return ""
        return answer

    def _prefix(self, question_type: str) -> str:
        prefixes = {
            "product": "这个问题可以直接从产品能力来看。 ",
            "competitor": "我们可以客观对比来看。 ",
            "technical": "从技术实现角度看，",
        }
        return prefixes.get(question_type, "")

    def _reference_line(self, references: List[KnowledgeSearchResult]) -> str:
        if not references:
            return ""
        titles = "、".join(dict.fromkeys(result.title for result in references[:3]))
        return f"\n\n参考知识库：{titles}。"

    def _action_line(self, question_type: str) -> str:
        if question_type == "product":
            return "\n\n如果您愿意，我可以接着切到对应PPT页做一个功能演示。"
        if question_type == "technical":
            return "\n\n我建议后续结合您的现有系统架构，补充一张接口、数据流和部署方式的架构图。"
        if question_type == "competitor":
            return "\n\n更合适的下一步，是基于贵司实际场景做一张差异化评估表。"
        return ""

    def _suggested_actions(self, question_type: str) -> List[str]:
        actions = {
            "product": ["展示功能页面", "继续追问业务场景", "切换到PPT演示"],
            "technical": ["展示架构图", "安排技术交流", "收集系统集成信息"],
            "competitor": ["输出竞品对比表", "强调差异化价值", "确认客户评估维度"],
            "unknown": ["转人工确认"],
        }
        return actions.get(question_type, ["继续沟通"])
