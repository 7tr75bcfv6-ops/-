from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional
from uuid import uuid4


class AgentStatus(str, Enum):
    IDLE = "idle"
    RUNNING = "running"
    PAUSED = "paused"
    INTERRUPTED = "interrupted"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class AgentContext:
    session_id: str
    customer_id: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class AgentEvent:
    event_id: str
    event_type: str
    payload: Dict[str, Any]
    created_at: datetime = field(default_factory=datetime.utcnow)


@dataclass
class AgentResult:
    success: bool
    status: AgentStatus
    data: Dict[str, Any] = field(default_factory=dict)
    error: Optional[str] = None


class BaseAgent(ABC):
    """Agent 基类，提供状态、事件记忆、中断与恢复能力。"""

    name: str = "base-agent"

    def __init__(self) -> None:
        self.status = AgentStatus.IDLE
        self.events: List[AgentEvent] = []
        self.last_error: Optional[str] = None

    @abstractmethod
    async def run(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        raise NotImplementedError

    def record_event(self, event_type: str, payload: Optional[Dict[str, Any]] = None) -> AgentEvent:
        event = AgentEvent(
            event_id=str(uuid4()),
            event_type=event_type,
            payload=payload or {},
        )
        self.events.append(event)
        return event

    def interrupt(self, reason: str = "manual_interrupt") -> AgentResult:
        self.status = AgentStatus.INTERRUPTED
        self.record_event("interrupt", {"reason": reason})
        return AgentResult(success=True, status=self.status, data={"reason": reason})

    def pause(self, reason: str = "manual_pause") -> AgentResult:
        self.status = AgentStatus.PAUSED
        self.record_event("pause", {"reason": reason})
        return AgentResult(success=True, status=self.status, data={"reason": reason})

    def resume(self) -> AgentResult:
        self.status = AgentStatus.RUNNING
        self.record_event("resume")
        return AgentResult(success=True, status=self.status)

    def complete(self, data: Optional[Dict[str, Any]] = None) -> AgentResult:
        self.status = AgentStatus.COMPLETED
        self.record_event("complete", data or {})
        return AgentResult(success=True, status=self.status, data=data or {})

    def fail(self, error: Exception) -> AgentResult:
        self.status = AgentStatus.FAILED
        self.last_error = str(error)
        self.record_event("fail", {"error": self.last_error})
        return AgentResult(success=False, status=self.status, error=self.last_error)

    def reset(self) -> None:
        self.status = AgentStatus.IDLE
        self.events.clear()
        self.last_error = None

    def snapshot(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "status": self.status.value,
            "last_error": self.last_error,
            "events": [
                {
                    "event_id": event.event_id,
                    "event_type": event.event_type,
                    "payload": event.payload,
                    "created_at": event.created_at.isoformat(),
                }
                for event in self.events[-20:]
            ],
        }

