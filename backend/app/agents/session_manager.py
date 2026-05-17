from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Optional

from sqlalchemy.orm import Session as DBSession

from app.models.customer import Customer
from app.models.session import Session as VisitSession


class FlowState(str, Enum):
    IDLE = "IDLE"
    PRESENTING = "PRESENTING"
    QA = "QA"
    DEMO = "DEMO"
    SUMMARY = "SUMMARY"


@dataclass(frozen=True)
class SessionSnapshot:
    session_id: str
    customer_id: str
    flow_state: str
    status: str = "active"
    manual_takeover: bool = False
    takeover_by: Optional[str] = None
    remote_support: Optional[dict[str, Any]] = None
    summary: str = ""
    last_event: str = ""
    updated_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class SessionManager:
    """全局会话状态管理器。

    状态机：
    IDLE --[开始宣讲]--> PRESENTING --[宣讲完成]--> QA --[需要演示]-->
    DEMO --[演示完成]--> SUMMARY --[生成纪要]--> IDLE
    """

    TRANSITIONS = {
        FlowState.IDLE: {"开始宣讲": FlowState.PRESENTING},
        FlowState.PRESENTING: {"宣讲完成": FlowState.QA},
        FlowState.QA: {"需要演示": FlowState.DEMO},
        FlowState.DEMO: {"演示完成": FlowState.SUMMARY},
        FlowState.SUMMARY: {"生成纪要": FlowState.IDLE},
    }

    TRIGGER_ALIASES = {
        "start_presentation": "开始宣讲",
        "presentation_done": "宣讲完成",
        "need_demo": "需要演示",
        "start_demo": "需要演示",
        "demo_done": "演示完成",
        "summary_generated": "生成纪要",
        "notes_generated": "生成纪要",
    }

    def __init__(self, db: Optional[DBSession] = None):
        self.db = db
        self._states: dict[str, SessionSnapshot] = {}

    def ensure_session(
        self,
        session_id: str,
        customer_id: Optional[str] = None,
        title: str = "售前协同会话",
        visit_type: str = "demo",
    ) -> SessionSnapshot:
        resolved_session_id = self._normalize_session_id(session_id)
        resolved_customer_id = self._normalize_customer_id(customer_id)

        if self.db is None:
            snapshot = self._states.get(resolved_session_id)
            if snapshot:
                return snapshot
            snapshot = SessionSnapshot(
                session_id=resolved_session_id,
                customer_id=resolved_customer_id,
                flow_state=FlowState.IDLE.value,
            )
            self._states[resolved_session_id] = snapshot
            return snapshot

        customer = self.db.get(Customer, resolved_customer_id)
        if not customer:
            customer = Customer(id=resolved_customer_id, name="默认客户", company="演示客户", stage="demo")
            self.db.add(customer)
            self.db.flush()

        visit_session = self.db.get(VisitSession, resolved_session_id)
        if not visit_session:
            visit_session = VisitSession(
                id=resolved_session_id,
                customer_id=customer.id,
                title=title,
                status="active",
                visit_type=visit_type,
            )
            self.db.add(visit_session)
            self.db.flush()

        metadata = self._load_metadata(visit_session.metadata_json)
        flow = metadata.get("flow", {})
        snapshot = SessionSnapshot(
            session_id=visit_session.id,
            customer_id=visit_session.customer_id,
            flow_state=str(flow.get("state") or FlowState.IDLE.value),
            status=visit_session.status,
            manual_takeover=bool(flow.get("manual_takeover", False)),
            takeover_by=flow.get("takeover_by"),
            remote_support=flow.get("remote_support"),
            summary=visit_session.summary or str(flow.get("summary") or ""),
            last_event=str(flow.get("last_event") or ""),
            updated_at=str(flow.get("updated_at") or datetime.utcnow().isoformat()),
            metadata={key: value for key, value in metadata.items() if key != "flow"},
        )
        self._states[resolved_session_id] = snapshot
        return snapshot

    def transition(
        self,
        session_id: str,
        trigger: str,
        customer_id: Optional[str] = None,
        payload: Optional[dict[str, Any]] = None,
    ) -> SessionSnapshot:
        snapshot = self.ensure_session(session_id, customer_id)
        normalized_trigger = self.TRIGGER_ALIASES.get(trigger, trigger)
        current = self._coerce_state(snapshot.flow_state)
        allowed = self.TRANSITIONS.get(current, {})
        if normalized_trigger not in allowed:
            raise ValueError(
                f"invalid flow transition: {current.value} --[{normalized_trigger}]--> ?"
            )

        next_state = allowed[normalized_trigger]
        metadata = dict(snapshot.metadata)
        events = list(metadata.get("flow_events") or [])
        events.append(
            {
                "trigger": normalized_trigger,
                "from": current.value,
                "to": next_state.value,
                "payload": payload or {},
                "created_at": datetime.utcnow().isoformat(),
            }
        )
        metadata["flow_events"] = events[-80:]
        return self._save_snapshot(
            session_id=snapshot.session_id,
            customer_id=snapshot.customer_id,
            state=next_state,
            status="active",
            manual_takeover=snapshot.manual_takeover,
            takeover_by=snapshot.takeover_by,
            remote_support=snapshot.remote_support,
            summary=snapshot.summary,
            last_event=normalized_trigger,
            metadata=metadata,
        )

    def force_state(
        self,
        session_id: str,
        state: FlowState,
        customer_id: Optional[str] = None,
        reason: str = "force_state",
    ) -> SessionSnapshot:
        snapshot = self.ensure_session(session_id, customer_id)
        metadata = dict(snapshot.metadata)
        events = list(metadata.get("flow_events") or [])
        events.append(
            {
                "trigger": reason,
                "from": snapshot.flow_state,
                "to": state.value,
                "created_at": datetime.utcnow().isoformat(),
            }
        )
        metadata["flow_events"] = events[-80:]
        return self._save_snapshot(
            session_id=snapshot.session_id,
            customer_id=snapshot.customer_id,
            state=state,
            status="active",
            manual_takeover=snapshot.manual_takeover,
            takeover_by=snapshot.takeover_by,
            remote_support=snapshot.remote_support,
            summary=snapshot.summary,
            last_event=reason,
            metadata=metadata,
        )

    def request_manual_takeover(
        self,
        session_id: str,
        operator_id: str,
        reason: str,
        customer_id: Optional[str] = None,
    ) -> SessionSnapshot:
        snapshot = self.ensure_session(session_id, customer_id)
        metadata = dict(snapshot.metadata)
        metadata["takeover_reason"] = reason
        metadata["takeover_started_at"] = datetime.utcnow().isoformat()
        return self._save_snapshot(
            session_id=snapshot.session_id,
            customer_id=snapshot.customer_id,
            state=self._coerce_state(snapshot.flow_state),
            status="manual_takeover",
            manual_takeover=True,
            takeover_by=operator_id,
            remote_support=snapshot.remote_support,
            summary=snapshot.summary,
            last_event="人工接管",
            metadata=metadata,
        )

    def release_manual_takeover(
        self,
        session_id: str,
        reason: str,
        customer_id: Optional[str] = None,
    ) -> SessionSnapshot:
        snapshot = self.ensure_session(session_id, customer_id)
        metadata = dict(snapshot.metadata)
        metadata["takeover_release_reason"] = reason
        metadata["takeover_released_at"] = datetime.utcnow().isoformat()
        return self._save_snapshot(
            session_id=snapshot.session_id,
            customer_id=snapshot.customer_id,
            state=self._coerce_state(snapshot.flow_state),
            status="active",
            manual_takeover=False,
            takeover_by=None,
            remote_support=snapshot.remote_support,
            summary=snapshot.summary,
            last_event="释放接管",
            metadata=metadata,
        )

    def attach_remote_support(
        self,
        session_id: str,
        ticket: dict[str, Any],
        customer_id: Optional[str] = None,
    ) -> SessionSnapshot:
        snapshot = self.ensure_session(session_id, customer_id)
        metadata = dict(snapshot.metadata)
        tickets = list(metadata.get("support_tickets") or [])
        tickets.append(ticket)
        metadata["support_tickets"] = tickets[-30:]
        return self._save_snapshot(
            session_id=snapshot.session_id,
            customer_id=snapshot.customer_id,
            state=self._coerce_state(snapshot.flow_state),
            status=snapshot.status,
            manual_takeover=snapshot.manual_takeover,
            takeover_by=snapshot.takeover_by,
            remote_support=ticket,
            summary=snapshot.summary,
            last_event="远程支援",
            metadata=metadata,
        )

    def update_summary(self, session_id: str, summary: str, customer_id: Optional[str] = None) -> SessionSnapshot:
        snapshot = self.ensure_session(session_id, customer_id)
        return self._save_snapshot(
            session_id=snapshot.session_id,
            customer_id=snapshot.customer_id,
            state=self._coerce_state(snapshot.flow_state),
            status=snapshot.status,
            manual_takeover=snapshot.manual_takeover,
            takeover_by=snapshot.takeover_by,
            remote_support=snapshot.remote_support,
            summary=summary,
            last_event="更新纪要",
            metadata=snapshot.metadata,
        )

    def _save_snapshot(
        self,
        session_id: str,
        customer_id: str,
        state: FlowState,
        status: str,
        manual_takeover: bool,
        takeover_by: Optional[str],
        remote_support: Optional[dict[str, Any]],
        summary: str,
        last_event: str,
        metadata: dict[str, Any],
    ) -> SessionSnapshot:
        updated_at = datetime.utcnow().isoformat()
        snapshot = SessionSnapshot(
            session_id=session_id,
            customer_id=customer_id,
            flow_state=state.value,
            status=status,
            manual_takeover=manual_takeover,
            takeover_by=takeover_by,
            remote_support=remote_support,
            summary=summary,
            last_event=last_event,
            updated_at=updated_at,
            metadata=metadata,
        )
        self._states[session_id] = snapshot

        if self.db is not None:
            visit_session = self.db.get(VisitSession, session_id)
            if visit_session:
                existing = self._load_metadata(visit_session.metadata_json)
                existing["flow"] = {
                    "state": state.value,
                    "manual_takeover": manual_takeover,
                    "takeover_by": takeover_by,
                    "remote_support": remote_support,
                    "summary": summary,
                    "last_event": last_event,
                    "updated_at": updated_at,
                }
                for key, value in metadata.items():
                    existing[key] = value
                visit_session.status = status
                visit_session.summary = summary or visit_session.summary
                visit_session.metadata_json = json.dumps(existing, ensure_ascii=False)
                self.db.commit()
        return snapshot

    def _load_metadata(self, raw: str | None) -> dict[str, Any]:
        if not raw:
            return {}
        try:
            data = json.loads(raw)
            return data if isinstance(data, dict) else {}
        except json.JSONDecodeError:
            return {}

    def _coerce_state(self, value: str) -> FlowState:
        try:
            return FlowState(value)
        except ValueError:
            return FlowState.IDLE

    def _normalize_session_id(self, session_id: str) -> str:
        return str(session_id or "default").strip() or "default"

    def _normalize_customer_id(self, customer_id: Optional[str]) -> str:
        return str(customer_id or "default-customer").strip() or "default-customer"
