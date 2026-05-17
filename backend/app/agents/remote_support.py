from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import Any, Optional
from uuid import uuid4


@dataclass(frozen=True)
class ExpertProfile:
    expert_id: str
    name: str
    role: str
    skills: list[str]
    online: bool = True

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class SupportTicket:
    ticket_id: str
    session_id: str
    question: str
    category: str
    priority: str
    requester: str
    status: str
    expert: Optional[dict[str, Any]]
    context: dict[str, Any] = field(default_factory=dict)
    expert_replies: list[dict[str, Any]] = field(default_factory=list)
    created_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    updated_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class RemoteSupportHub:
    """远程支援模块。

    当前实现提供本地专家路由和工单状态管理，后续可将 request_support /
    add_expert_reply 接到 IM、CRM 或工单系统。
    """

    def __init__(self, experts: Optional[list[ExpertProfile]] = None):
        self.experts = experts or self._default_experts()
        self.tickets: dict[str, SupportTicket] = {}

    def list_experts(self, category: Optional[str] = None, online_only: bool = True) -> list[dict[str, Any]]:
        experts = self.experts
        if online_only:
            experts = [expert for expert in experts if expert.online]
        if category:
            normalized = category.lower()
            experts = [
                expert
                for expert in experts
                if normalized in {skill.lower() for skill in expert.skills}
                or normalized in expert.role.lower()
            ]
        return [expert.to_dict() for expert in experts]

    def register_expert(self, expert: ExpertProfile) -> ExpertProfile:
        self.experts = [item for item in self.experts if item.expert_id != expert.expert_id]
        self.experts.append(expert)
        return expert

    def request_support(
        self,
        session_id: str,
        question: str,
        category: str = "unknown",
        priority: str = "normal",
        requester: str = "sales",
        context: Optional[dict[str, Any]] = None,
    ) -> SupportTicket:
        expert = self._select_expert(category)
        ticket = SupportTicket(
            ticket_id=str(uuid4()),
            session_id=session_id,
            question=question,
            category=category,
            priority=priority,
            requester=requester,
            status="connected" if expert else "queued",
            expert=expert.to_dict() if expert else None,
            context=context or {},
        )
        self.tickets[ticket.ticket_id] = ticket
        return ticket

    def add_expert_reply(
        self,
        ticket_id: str,
        reply: str,
        expert_id: Optional[str] = None,
    ) -> SupportTicket:
        ticket = self._get_ticket(ticket_id)
        expert = self._find_expert(expert_id) if expert_id else None
        ticket.expert_replies.append(
            {
                "reply": reply,
                "expert_id": expert.expert_id if expert else (ticket.expert or {}).get("expert_id"),
                "expert_name": expert.name if expert else (ticket.expert or {}).get("name"),
                "created_at": datetime.utcnow().isoformat(),
            }
        )
        ticket.status = "answered"
        ticket.updated_at = datetime.utcnow().isoformat()
        return ticket

    def close_ticket(self, ticket_id: str, resolution: str = "") -> SupportTicket:
        ticket = self._get_ticket(ticket_id)
        ticket.status = "closed"
        ticket.updated_at = datetime.utcnow().isoformat()
        if resolution:
            ticket.expert_replies.append(
                {
                    "reply": resolution,
                    "expert_id": (ticket.expert or {}).get("expert_id"),
                    "expert_name": (ticket.expert or {}).get("name"),
                    "created_at": datetime.utcnow().isoformat(),
                    "type": "resolution",
                }
            )
        return ticket

    def session_tickets(self, session_id: str) -> list[dict[str, Any]]:
        return [ticket.to_dict() for ticket in self.tickets.values() if ticket.session_id == session_id]

    def _select_expert(self, category: str) -> Optional[ExpertProfile]:
        normalized = category.lower()
        direct = [
            expert
            for expert in self.experts
            if expert.online and normalized in {skill.lower() for skill in expert.skills}
        ]
        if direct:
            return direct[0]

        fallback_map = {
            "price": "sales",
            "competitor": "sales",
            "technical": "technical",
            "product": "product",
            "unknown": "product",
        }
        fallback_skill = fallback_map.get(normalized, "product")
        for expert in self.experts:
            if expert.online and fallback_skill in {skill.lower() for skill in expert.skills}:
                return expert
        return next((expert for expert in self.experts if expert.online), None)

    def _find_expert(self, expert_id: Optional[str]) -> Optional[ExpertProfile]:
        if not expert_id:
            return None
        return next((expert for expert in self.experts if expert.expert_id == expert_id), None)

    def _get_ticket(self, ticket_id: str) -> SupportTicket:
        if ticket_id not in self.tickets:
            raise ValueError(f"support ticket not found: {ticket_id}")
        return self.tickets[ticket_id]

    def _default_experts(self) -> list[ExpertProfile]:
        return [
            ExpertProfile(
                expert_id="expert-product",
                name="产品专家",
                role="产品方案顾问",
                skills=["product", "unknown", "demo"],
            ),
            ExpertProfile(
                expert_id="expert-technical",
                name="技术专家",
                role="解决方案架构师",
                skills=["technical", "architecture", "integration"],
            ),
            ExpertProfile(
                expert_id="expert-sales",
                name="销售经理",
                role="商务负责人",
                skills=["price", "competitor", "sales"],
            ),
        ]
