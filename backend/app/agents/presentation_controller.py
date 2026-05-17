from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional


class PresentationStatus(str, Enum):
    IDLE = "idle"
    RUNNING = "running"
    PAUSED = "paused"
    INTERRUPTED = "interrupted"
    COMPLETED = "completed"
    STOPPED = "stopped"


@dataclass
class PresentationStep:
    slide_number: int
    title: str
    script: str
    estimated_seconds: int
    interaction_prompt: Optional[str] = None


@dataclass
class PresentationRuntimeState:
    session_id: str
    status: PresentationStatus = PresentationStatus.IDLE
    current_index: int = 0
    pace: str = "normal"
    started_at: Optional[datetime] = None
    paused_at: Optional[datetime] = None
    interrupted_at: Optional[datetime] = None
    last_reaction: Dict[str, Any] = field(default_factory=dict)


class PresentationController:
    """宣讲控制器：控制翻页、节奏、中断与恢复。"""

    PACE_MULTIPLIERS = {
        "slow": 1.3,
        "normal": 1.0,
        "fast": 0.75,
    }

    def __init__(self) -> None:
        self.steps: List[PresentationStep] = []
        self.state = PresentationRuntimeState(session_id="default-presentation")

    def load_script(self, script: str, session_id: str = "default-presentation") -> List[PresentationStep]:
        self.steps = self._build_steps(script)
        self.state = PresentationRuntimeState(session_id=session_id)
        return self.steps

    def start(self, start_slide: int = 1) -> Dict[str, Any]:
        if not self.steps:
            self.steps = self._build_steps("欢迎了解智售通。")
        self.state.status = PresentationStatus.RUNNING
        self.state.started_at = datetime.utcnow()
        self.state.current_index = self._index_for_slide(start_slide)
        return self.snapshot()

    def stop(self) -> Dict[str, Any]:
        self.state.status = PresentationStatus.STOPPED
        return self.snapshot()

    def interrupt(self, reason: str = "customer_question") -> Dict[str, Any]:
        self.state.status = PresentationStatus.INTERRUPTED
        self.state.interrupted_at = datetime.utcnow()
        self.state.last_reaction = {"reason": reason}
        return self.snapshot()

    def pause(self, reason: str = "manual_pause") -> Dict[str, Any]:
        self.state.status = PresentationStatus.PAUSED
        self.state.paused_at = datetime.utcnow()
        self.state.last_reaction = {"reason": reason}
        return self.snapshot()

    def resume(self) -> Dict[str, Any]:
        self.state.status = PresentationStatus.RUNNING
        self.state.paused_at = None
        self.state.interrupted_at = None
        return self.snapshot()

    def next_slide(self) -> Dict[str, Any]:
        if self.state.current_index < len(self.steps) - 1:
            self.state.current_index += 1
            self.state.status = PresentationStatus.RUNNING
        else:
            self.state.status = PresentationStatus.COMPLETED
        return self.snapshot()

    def previous_slide(self) -> Dict[str, Any]:
        if self.state.current_index > 0:
            self.state.current_index -= 1
        self.state.status = PresentationStatus.RUNNING
        return self.snapshot()

    def jump_to_slide(self, slide_number: int) -> Dict[str, Any]:
        self.state.current_index = self._index_for_slide(slide_number)
        self.state.status = PresentationStatus.RUNNING
        return self.snapshot()

    def adjust_pace(self, customer_reaction: Dict[str, Any]) -> Dict[str, Any]:
        """根据客户反应调整讲解节奏。

        支持 reaction:
        - confused / question / low_engagement -> slow
        - interested / engaged -> normal
        - impatient / time_limited -> fast
        """
        reaction = str(customer_reaction.get("reaction") or customer_reaction.get("type") or "").lower()
        self.state.last_reaction = customer_reaction
        if reaction in {"confused", "question", "low_engagement", "疑惑", "提问"}:
            self.state.pace = "slow"
        elif reaction in {"impatient", "time_limited", "赶时间", "不耐烦"}:
            self.state.pace = "fast"
        else:
            self.state.pace = "normal"
        return self.snapshot()

    def should_advance(self, elapsed_seconds: int) -> bool:
        step = self.current_step()
        if step is None or self.state.status != PresentationStatus.RUNNING:
            return False
        multiplier = self.PACE_MULTIPLIERS.get(self.state.pace, 1.0)
        return elapsed_seconds >= int(step.estimated_seconds * multiplier)

    def current_step(self) -> Optional[PresentationStep]:
        if not self.steps:
            return None
        return self.steps[min(self.state.current_index, len(self.steps) - 1)]

    def snapshot(self) -> Dict[str, Any]:
        step = self.current_step()
        return {
            "session_id": self.state.session_id,
            "status": self.state.status.value,
            "pace": self.state.pace,
            "current_slide": step.slide_number if step else 0,
            "current_index": self.state.current_index,
            "total_slides": len(self.steps),
            "script": step.script if step else "",
            "title": step.title if step else "",
            "estimated_seconds": step.estimated_seconds if step else 0,
            "interaction_prompt": step.interaction_prompt if step else None,
            "last_reaction": self.state.last_reaction,
            "started_at": self.state.started_at.isoformat() if self.state.started_at else None,
        }

    def _index_for_slide(self, slide_number: int) -> int:
        for index, step in enumerate(self.steps):
            if step.slide_number == slide_number:
                return index
        return max(0, min(slide_number - 1, len(self.steps) - 1))

    def _build_steps(self, script: str) -> List[PresentationStep]:
        blocks = [block.strip() for block in script.split("\n\n") if block.strip()]
        if not blocks:
            blocks = [script.strip() or "欢迎了解智售通。"]

        steps = []
        for index, block in enumerate(blocks, start=1):
            title = self._infer_title(block, index)
            estimated_seconds = max(25, min(120, len(block) // 6))
            interaction_prompt = "这里可以暂停一下，看看客户是否有问题。" if index % 2 == 0 else None
            steps.append(
                PresentationStep(
                    slide_number=index,
                    title=title,
                    script=block,
                    estimated_seconds=estimated_seconds,
                    interaction_prompt=interaction_prompt,
                )
            )
        return steps

    def _infer_title(self, block: str, index: int) -> str:
        first_sentence = block.replace("\n", " ").split("。")[0].strip()
        if first_sentence.startswith("第") and "页" in first_sentence:
            return first_sentence[:40]
        if index == 1:
            return "开场介绍"
        return f"宣讲第{index}页"

