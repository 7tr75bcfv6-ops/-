from __future__ import annotations

from typing import Any, Optional

from sqlalchemy.orm import Session as DBSession

from app.agents.base_agent import AgentStatus, BaseAgent
from app.agents.meeting_notes import MeetingNotesGenerator
from app.agents.presenter_agent import PresenterAgent
from app.agents.qa_agent import QAAgent
from app.agents.remote_support import RemoteSupportHub
from app.agents.session_manager import FlowState, SessionManager
from app.models.chat import ChatRequest


class AgentCoordinator(BaseAgent):
    """协同 Agent：编排宣讲、问答、演示、总结和人工/专家介入。"""

    name = "coordinator-agent"

    def __init__(
        self,
        qa_agent: QAAgent,
        presenter_agent: PresenterAgent,
        db: Optional[DBSession] = None,
        session_manager: Optional[SessionManager] = None,
        meeting_notes: Optional[MeetingNotesGenerator] = None,
        remote_support: Optional[RemoteSupportHub] = None,
    ):
        super().__init__()
        self.qa_agent = qa_agent
        self.presenter_agent = presenter_agent
        self.db = db or getattr(qa_agent, "db", None)
        self.session_manager = session_manager or SessionManager(db=self.db)
        self.meeting_notes = meeting_notes or MeetingNotesGenerator(
            llm_service=getattr(qa_agent, "llm_service", None),
            db=self.db,
        )
        self.remote_support = remote_support or RemoteSupportHub()

    async def run(self, payload: dict[str, Any]) -> dict[str, Any]:
        task_type = str(payload.get("task_type") or payload.get("action") or "status")
        return await self.dispatch(task_type, payload)

    async def dispatch(self, task_type: str, payload: dict[str, Any]) -> dict[str, Any]:
        task = self._normalize_task(task_type, payload)
        if task == "start_presentation":
            return await self.start_presentation(payload)
        if task == "presentation_done":
            return await self.finish_presentation(payload)
        if task == "qa":
            return await self.answer_question(payload)
        if task == "demo":
            return await self.start_demo(payload)
        if task == "demo_done":
            return await self.finish_demo(payload)
        if task == "summary":
            return await self.generate_summary(payload)
        if task == "manual_takeover":
            return self.request_manual_takeover(payload)
        if task == "release_takeover":
            return self.release_manual_takeover(payload)
        if task == "remote_support":
            return self.request_remote_support(payload)
        if task == "expert_reply":
            return self.record_expert_reply(payload)
        if task == "status":
            return self.status_payload(payload)
        if task == "reset":
            return self.reset_session(payload)

        # Backward compatibility for the original thin dispatcher.
        if task_type == "presentation":
            return await self.presenter_agent.run(payload)
        if task_type == "qa":
            return await self.qa_agent.run(payload)
        raise ValueError(f"unsupported coordinator task type: {task_type}")

    async def start_presentation(self, payload: dict[str, Any]) -> dict[str, Any]:
        session_id = self._session_id(payload)
        customer_id = payload.get("customer_id")
        snapshot = self.session_manager.transition(
            session_id=session_id,
            trigger="开始宣讲",
            customer_id=customer_id,
            payload=payload,
        )
        result = await self.presenter_agent.run({**payload, "action": "start", "session_id": session_id})
        self.status = AgentStatus.RUNNING
        self.record_event("coordinator_start_presentation", {"session_id": session_id})
        return self._response("presentation_started", snapshot=snapshot, result=result)

    async def finish_presentation(self, payload: dict[str, Any]) -> dict[str, Any]:
        session_id = self._session_id(payload)
        presenter_result = self.presenter_agent.stop()
        snapshot = self.session_manager.transition(
            session_id=session_id,
            trigger="宣讲完成",
            customer_id=payload.get("customer_id"),
            payload=payload,
        )
        self.record_event("coordinator_presentation_done", {"session_id": session_id})
        return self._response("qa_ready", snapshot=snapshot, result=presenter_result)

    async def answer_question(self, payload: dict[str, Any]) -> dict[str, Any]:
        session_id = self._session_id(payload)
        snapshot = self.session_manager.ensure_session(session_id, payload.get("customer_id"))
        if snapshot.flow_state == FlowState.PRESENTING.value:
            self.presenter_agent.interrupt("customer_question")
            snapshot = self.session_manager.transition(
                session_id=session_id,
                trigger="宣讲完成",
                customer_id=payload.get("customer_id"),
                payload={"reason": "customer_question"},
            )

        if snapshot.manual_takeover and not payload.get("force_agent"):
            return self._response(
                "manual_takeover_active",
                snapshot=snapshot,
                result={
                    "message": "销售已接管当前会话，AI暂不自动回答。可设置 force_agent=true 获取辅助建议。",
                    "takeover_by": snapshot.takeover_by,
                },
            )

        request = ChatRequest(
            question=str(payload.get("question") or payload.get("text") or ""),
            session_id=session_id,
            customer_id=payload.get("customer_id"),
            stream=bool(payload.get("stream", False)),
        )
        qa_response = await self.qa_agent.answer(request)
        result = qa_response.model_dump()
        support_ticket = None
        if result.get("redirect") and payload.get("auto_remote_support", True):
            support_ticket = self.remote_support.request_support(
                session_id=session_id,
                question=request.question,
                category=str(result.get("question_type") or "unknown"),
                priority="normal",
                requester=str(payload.get("requester") or "qa-agent"),
                context={
                    "confidence": result.get("confidence"),
                    "strategy": result.get("strategy"),
                    "references": result.get("references", []),
                },
            ).to_dict()
            snapshot = self.session_manager.attach_remote_support(
                session_id=session_id,
                ticket=support_ticket,
                customer_id=payload.get("customer_id"),
            )

        self.record_event(
            "coordinator_qa_answer",
            {
                "session_id": session_id,
                "question_type": result.get("question_type"),
                "confidence": result.get("confidence"),
                "remote_support": bool(support_ticket),
            },
        )
        return self._response("qa_answered", snapshot=snapshot, result=result, support_ticket=support_ticket)

    async def start_demo(self, payload: dict[str, Any]) -> dict[str, Any]:
        session_id = self._session_id(payload)
        snapshot = self.session_manager.transition(
            session_id=session_id,
            trigger="需要演示",
            customer_id=payload.get("customer_id"),
            payload=payload,
        )
        demo_payload = {**payload, "session_id": session_id}
        if payload.get("slide") or payload.get("slide_number"):
            demo_payload["action"] = "jump"
        else:
            demo_payload["action"] = str(payload.get("action") or "status")
        result = await self.presenter_agent.run(demo_payload)
        self.record_event("coordinator_demo_started", {"session_id": session_id})
        return self._response("demo_started", snapshot=snapshot, result=result)

    async def finish_demo(self, payload: dict[str, Any]) -> dict[str, Any]:
        session_id = self._session_id(payload)
        snapshot = self.session_manager.transition(
            session_id=session_id,
            trigger="演示完成",
            customer_id=payload.get("customer_id"),
            payload=payload,
        )
        self.record_event("coordinator_demo_done", {"session_id": session_id})
        return self._response("summary_ready", snapshot=snapshot, result={"message": "演示已完成，可以生成会议纪要。"})

    async def generate_summary(self, payload: dict[str, Any]) -> dict[str, Any]:
        session_id = self._session_id(payload)
        current = self.session_manager.ensure_session(session_id, payload.get("customer_id"))
        if current.flow_state != FlowState.SUMMARY.value:
            current = self.session_manager.force_state(
                session_id=session_id,
                state=FlowState.SUMMARY,
                customer_id=payload.get("customer_id"),
                reason="manual_summary_generation",
            )
        notes = await self.meeting_notes.generate(
            session_id=session_id,
            extra_notes=str(payload.get("extra_notes") or ""),
        )
        snapshot = self.session_manager.update_summary(session_id=session_id, summary=notes.summary)
        snapshot = self.session_manager.transition(
            session_id=session_id,
            trigger="生成纪要",
            customer_id=payload.get("customer_id"),
            payload={"notes_id": notes.notes_id, "summary": notes.summary},
        )
        self.status = AgentStatus.COMPLETED
        self.record_event("coordinator_summary_generated", {"session_id": session_id, "notes_id": notes.notes_id})
        return self._response(
            "summary_generated",
            snapshot=snapshot,
            result=notes.to_dict(),
            previous_state=current.to_dict(),
        )

    def request_manual_takeover(self, payload: dict[str, Any]) -> dict[str, Any]:
        snapshot = self.session_manager.request_manual_takeover(
            session_id=self._session_id(payload),
            operator_id=str(payload.get("operator_id") or payload.get("sales_id") or "sales"),
            reason=str(payload.get("reason") or "销售人工接管"),
            customer_id=payload.get("customer_id"),
        )
        self.presenter_agent.pause("manual_takeover")
        self.record_event("coordinator_manual_takeover", {"session_id": snapshot.session_id, "operator_id": snapshot.takeover_by})
        return self._response("manual_takeover_enabled", snapshot=snapshot, result={"message": "销售已接管当前会话。"})

    def release_manual_takeover(self, payload: dict[str, Any]) -> dict[str, Any]:
        snapshot = self.session_manager.release_manual_takeover(
            session_id=self._session_id(payload),
            reason=str(payload.get("reason") or "人工接管结束"),
            customer_id=payload.get("customer_id"),
        )
        self.record_event("coordinator_manual_release", {"session_id": snapshot.session_id})
        return self._response("manual_takeover_released", snapshot=snapshot, result={"message": "AI协同流程已恢复。"})

    def request_remote_support(self, payload: dict[str, Any]) -> dict[str, Any]:
        session_id = self._session_id(payload)
        ticket = self.remote_support.request_support(
            session_id=session_id,
            question=str(payload.get("question") or payload.get("issue") or "需要后台专家支援"),
            category=str(payload.get("category") or payload.get("question_type") or "unknown"),
            priority=str(payload.get("priority") or "normal"),
            requester=str(payload.get("requester") or "sales"),
            context=payload.get("context") if isinstance(payload.get("context"), dict) else payload,
        )
        snapshot = self.session_manager.attach_remote_support(
            session_id=session_id,
            ticket=ticket.to_dict(),
            customer_id=payload.get("customer_id"),
        )
        self.record_event("coordinator_remote_support_requested", {"session_id": session_id, "ticket_id": ticket.ticket_id})
        return self._response("remote_support_connected", snapshot=snapshot, result=ticket.to_dict())

    def record_expert_reply(self, payload: dict[str, Any]) -> dict[str, Any]:
        ticket = self.remote_support.add_expert_reply(
            ticket_id=str(payload.get("ticket_id") or ""),
            reply=str(payload.get("reply") or payload.get("answer") or ""),
            expert_id=payload.get("expert_id"),
        )
        snapshot = self.session_manager.attach_remote_support(
            session_id=ticket.session_id,
            ticket=ticket.to_dict(),
            customer_id=payload.get("customer_id"),
        )
        self.record_event("coordinator_expert_reply", {"session_id": ticket.session_id, "ticket_id": ticket.ticket_id})
        return self._response("expert_reply_recorded", snapshot=snapshot, result=ticket.to_dict())

    def status_payload(self, payload: dict[str, Any]) -> dict[str, Any]:
        snapshot = self.session_manager.ensure_session(self._session_id(payload), payload.get("customer_id"))
        return self._response(
            "status",
            snapshot=snapshot,
            result={
                "coordinator": self.snapshot(),
                "presenter": self.presenter_agent.snapshot(),
                "qa": self.qa_agent.snapshot(),
                "remote_support": self.remote_support.session_tickets(snapshot.session_id),
            },
        )

    def reset_session(self, payload: dict[str, Any]) -> dict[str, Any]:
        snapshot = self.session_manager.force_state(
            session_id=self._session_id(payload),
            state=FlowState.IDLE,
            customer_id=payload.get("customer_id"),
            reason=str(payload.get("reason") or "manual_reset"),
        )
        self.record_event("coordinator_reset", {"session_id": snapshot.session_id})
        return self._response("reset", snapshot=snapshot, result={"message": "会话流程已回到空闲状态。"})

    def _normalize_task(self, task_type: str, payload: dict[str, Any]) -> str:
        action = str(payload.get("action") or task_type).strip().lower()
        aliases = {
            "开始宣讲": "start_presentation",
            "start_presentation": "start_presentation",
            "presentation_start": "start_presentation",
            "presentation": "start_presentation" if action in {"presentation", "start"} else action,
            "宣讲完成": "presentation_done",
            "presentation_done": "presentation_done",
            "finish_presentation": "presentation_done",
            "qa": "qa",
            "question": "qa",
            "ask": "qa",
            "需要演示": "demo",
            "demo": "demo",
            "start_demo": "demo",
            "演示完成": "demo_done",
            "demo_done": "demo_done",
            "finish_demo": "demo_done",
            "summary": "summary",
            "生成纪要": "summary",
            "meeting_notes": "summary",
            "manual_takeover": "manual_takeover",
            "人工接管": "manual_takeover",
            "release_takeover": "release_takeover",
            "释放接管": "release_takeover",
            "remote_support": "remote_support",
            "远程支援": "remote_support",
            "expert_reply": "expert_reply",
            "专家回复": "expert_reply",
            "status": "status",
            "reset": "reset",
        }
        return aliases.get(action, aliases.get(task_type, action))

    def _session_id(self, payload: dict[str, Any]) -> str:
        return str(payload.get("session_id") or payload.get("visit_session_id") or "default")

    def _response(
        self,
        event: str,
        snapshot: Any,
        result: Optional[dict[str, Any]] = None,
        **extra: Any,
    ) -> dict[str, Any]:
        return {
            "event": event,
            "session": snapshot.to_dict() if hasattr(snapshot, "to_dict") else snapshot,
            "result": result or {},
            **extra,
        }
