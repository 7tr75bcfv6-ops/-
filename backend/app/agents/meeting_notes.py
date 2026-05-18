from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import Any, Optional
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session as DBSession

from app.models.chat import Chat
from app.models.session import AnalyticsReport, Session as VisitSession
from app.services.llm_service import LLMService


@dataclass(frozen=True)
class MeetingNotes:
    notes_id: str
    session_id: str
    title: str
    summary: str
    key_points: list[str] = field(default_factory=list)
    customer_questions: list[str] = field(default_factory=list)
    action_items: list[str] = field(default_factory=list)
    risks: list[str] = field(default_factory=list)
    follow_ups: list[str] = field(default_factory=list)
    generated_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class MeetingNotesGenerator:
    """会议纪要生成器：优先 LLM，总是提供规则兜底。"""

    def __init__(
        self,
        llm_service: Optional[LLMService] = None,
        db: Optional[DBSession] = None,
        product_name: str = "智售通",
    ):
        self.llm_service = llm_service
        self.db = db
        self.product_name = product_name

    async def generate(
        self,
        session_id: str,
        extra_notes: str = "",
        max_messages: int = 120,
    ) -> MeetingNotes:
        visit_session = self._get_session(session_id)
        messages = self._load_messages(session_id, max_messages=max_messages)
        transcript = self._build_transcript(messages, extra_notes)
        notes = await self._llm_notes(visit_session, transcript)
        if notes is None:
            notes = self._fallback_notes(visit_session, messages, extra_notes)
        self._persist(notes)
        return notes

    async def _llm_notes(self, visit_session: Optional[VisitSession], transcript: str) -> Optional[MeetingNotes]:
        if self.llm_service is None or not transcript.strip():
            return None

        system_prompt = (
            f"你是{self.product_name}的售前会议纪要助手。"
            "请基于真实对话生成结构化纪要，不要编造未出现的信息。"
        )
        prompt = (
            "请输出严格 JSON，不要添加 Markdown。字段包括："
            "summary(string), key_points(list[string]), customer_questions(list[string]), "
            "action_items(list[string]), risks(list[string]), follow_ups(list[string])。\n\n"
            f"会话标题：{visit_session.title if visit_session else '售前协同会话'}\n"
            f"对话记录：\n{transcript[:8000]}"
        )
        raw = await self.llm_service.generate(prompt, system_prompt=system_prompt)
        if not raw.strip() or raw.startswith("这是智售通本地降级回答"):
            return None

        data = self._parse_json(raw)
        if not data:
            return None

        return MeetingNotes(
            notes_id=str(uuid4()),
            session_id=visit_session.id if visit_session else "default",
            title=f"{visit_session.title if visit_session else '售前协同会话'}纪要",
            summary=str(data.get("summary") or "本次会议围绕产品能力、客户问题和后续推进事项展开。"),
            key_points=self._string_list(data.get("key_points")),
            customer_questions=self._string_list(data.get("customer_questions")),
            action_items=self._string_list(data.get("action_items")),
            risks=self._string_list(data.get("risks")),
            follow_ups=self._string_list(data.get("follow_ups")),
        )

    def _fallback_notes(
        self,
        visit_session: Optional[VisitSession],
        messages: list[Chat],
        extra_notes: str,
    ) -> MeetingNotes:
        user_questions = [message.content for message in messages if message.role == "user"]
        assistant_answers = [message.content for message in messages if message.role == "assistant"]
        key_points = self._extract_key_points(assistant_answers, extra_notes)
        risks = self._extract_risks(messages, extra_notes)
        action_items = self._extract_actions(messages, risks)
        follow_ups = self._extract_follow_ups(user_questions, risks)

        if key_points:
            summary = "本次会议重点沟通了" + "、".join(key_points[:3]) + "。"
        elif user_questions:
            summary = f"本次会议围绕客户提出的{len(user_questions)}个问题进行了答复和跟进。"
        else:
            summary = "本次会议完成了售前沟通，暂无详细问答记录。"

        return MeetingNotes(
            notes_id=str(uuid4()),
            session_id=visit_session.id if visit_session else "default",
            title=f"{visit_session.title if visit_session else '售前协同会话'}纪要",
            summary=summary,
            key_points=key_points,
            customer_questions=user_questions[-12:],
            action_items=action_items,
            risks=risks,
            follow_ups=follow_ups,
        )

    def _get_session(self, session_id: str) -> Optional[VisitSession]:
        if self.db is None:
            return None
        return self.db.get(VisitSession, session_id)

    def _load_messages(self, session_id: str, max_messages: int) -> list[Chat]:
        if self.db is None:
            return []
        stmt = (
            select(Chat)
            .where(Chat.session_id == session_id)
            .order_by(Chat.created_at.asc())
            .limit(max_messages)
        )
        return list(self.db.scalars(stmt).all())

    def _build_transcript(self, messages: list[Chat], extra_notes: str) -> str:
        role_names = {"user": "客户", "assistant": "数字人"}
        lines = [f"{role_names.get(message.role, message.role)}：{message.content}" for message in messages]
        if extra_notes.strip():
            lines.append(f"销售补充记录：{extra_notes.strip()}")
        return "\n".join(lines)

    def _persist(self, notes: MeetingNotes) -> None:
        if self.db is None:
            return

        visit_session = self.db.get(VisitSession, notes.session_id)
        if visit_session:
            visit_session.summary = notes.summary
        else:
            return

        report = AnalyticsReport(
            tenant_id=visit_session.tenant_id,
            session_id=notes.session_id,
            customer_id=visit_session.customer_id,
            report_type="meeting_notes",
            lead_score=self._lead_score(notes),
            pain_points_json=json.dumps(notes.customer_questions, ensure_ascii=False),
            opportunities_json=json.dumps(notes.key_points, ensure_ascii=False),
            risks_json=json.dumps(notes.risks, ensure_ascii=False),
            action_items_json=json.dumps(notes.action_items + notes.follow_ups, ensure_ascii=False),
            summary=json.dumps(notes.to_dict(), ensure_ascii=False),
        )
        self.db.add(report)
        self.db.commit()

    def _parse_json(self, text: str) -> dict[str, Any]:
        cleaned = text.strip()
        match = re.search(r"\{.*\}", cleaned, re.S)
        if match:
            cleaned = match.group(0)
        try:
            data = json.loads(cleaned)
            return data if isinstance(data, dict) else {}
        except json.JSONDecodeError:
            return {}

    def _string_list(self, value: Any) -> list[str]:
        if isinstance(value, list):
            return [str(item).strip() for item in value if str(item).strip()]
        if isinstance(value, str) and value.strip():
            return [value.strip()]
        return []

    def _extract_key_points(self, answers: list[str], extra_notes: str) -> list[str]:
        text = "\n".join([*answers, extra_notes])
        candidates = []
        rules = {
            "AI数字人宣讲": ("数字人", "宣讲", "ppt", "PPT"),
            "实时问答与知识库检索": ("问答", "知识库", "RAG", "检索"),
            "客户洞察与会议纪要": ("客户洞察", "会议纪要", "总结"),
            "私有化部署与系统集成": ("私有化", "部署", "接口", "集成"),
            "价格和商务方案需进一步确认": ("价格", "报价", "费用", "商务"),
        }
        for label, keywords in rules.items():
            if any(keyword in text for keyword in keywords):
                candidates.append(label)
        return candidates[:8] or self._sentence_digest(text, limit=5)

    def _extract_risks(self, messages: list[Chat], extra_notes: str) -> list[str]:
        text = "\n".join([message.content for message in messages] + [extra_notes])
        risks = []
        if any(keyword in text for keyword in ("需要确认", "待跟进", "不确定", "无法确认")):
            risks.append("存在待确认问题，需要产品或技术同事补充答复。")
        if any(keyword in text for keyword in ("价格", "报价", "预算", "合同")):
            risks.append("价格和商务条款需销售经理进一步确认。")
        if any(keyword in text for keyword in ("竞品", "对比", "替代")):
            risks.append("客户可能处于竞品评估阶段，需要补充差异化材料。")
        return risks

    def _extract_actions(self, messages: list[Chat], risks: list[str]) -> list[str]:
        actions = []
        for message in messages:
            if message.role == "assistant" and message.references_json:
                data = self._parse_json(message.references_json)
                actions.extend(self._string_list(data.get("suggested_actions")))
        if risks:
            actions.append("销售跟进待确认问题并同步客户。")
        return list(dict.fromkeys(actions))[:10] or ["会后补充客户关心点并推进下一步沟通。"]

    def _extract_follow_ups(self, user_questions: list[str], risks: list[str]) -> list[str]:
        follow_ups = []
        if user_questions:
            follow_ups.append("整理客户问题清单并逐项闭环。")
        if risks:
            follow_ups.append("安排产品/技术/销售联合确认未决事项。")
        follow_ups.append("根据客户场景准备下一轮演示材料。")
        return list(dict.fromkeys(follow_ups))

    def _sentence_digest(self, text: str, limit: int) -> list[str]:
        sentences = re.split(r"[。！？\n]", text)
        return [item.strip()[:80] for item in sentences if item.strip()][:limit]

    def _lead_score(self, notes: MeetingNotes) -> int:
        score = 50 + len(notes.customer_questions) * 3 + len(notes.action_items) * 4 - len(notes.risks) * 5
        return max(0, min(100, score))
