from typing import Any, Dict, Optional

from app.agents.base_agent import AgentStatus, BaseAgent
from app.agents.presentation_controller import PresentationController
from app.agents.script_generator import ScriptGenerator
from app.services.llm_service import LLMService
from app.services.voice_service import VoiceService


class PresenterAgent(BaseAgent):
    """宣讲 Agent：生成个性化讲稿并控制宣讲节奏。"""

    name = "presenter-agent"

    def __init__(
        self,
        llm_service: LLMService,
        voice_service: VoiceService,
        script_generator: Optional[ScriptGenerator] = None,
        controller: Optional[PresentationController] = None,
    ):
        super().__init__()
        self.llm_service = llm_service
        self.voice_service = voice_service
        self.script_generator = script_generator or ScriptGenerator(llm_service)
        self.controller = controller or PresentationController()
        self.current_script = ""

    async def run(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        action = str(payload.get("action") or "start")
        if action == "start":
            return await self.start(payload)
        if action in {"next", "next_slide"}:
            return self.next_slide()
        if action in {"previous", "previous_slide", "prev"}:
            return self.previous_slide()
        if action == "jump":
            return self.jump_to_slide(int(payload.get("slide") or payload.get("slide_number") or 1))
        if action in {"pause", "interrupt"}:
            reason = str(payload.get("reason") or action)
            return self.interrupt(reason=reason) if action == "interrupt" else self.pause(reason=reason)
        if action == "resume":
            return self.resume_presentation()
        if action == "stop":
            return self.stop()
        if action in {"reaction", "adjust_pace"}:
            return await self.handle_customer_reaction(payload)
        if action == "status":
            return self.status_payload()
        raise ValueError(f"unsupported presenter action: {action}")

    async def start(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        topic = str(payload.get("topic") or "智售通产品宣讲")
        session_id = str(payload.get("session_id") or "default-presentation")
        start_slide = int(payload.get("start_slide") or payload.get("slide") or 1)
        ppt_content = payload.get("ppt_content")
        customer_info = payload.get("customer_info") or {}
        knowledge_summary = str(payload.get("knowledge_summary") or "")

        script = await self.script_generator.generate(
            ppt_content=ppt_content,
            customer_info=customer_info,
            knowledge_summary=knowledge_summary,
            topic=topic,
        )
        self.current_script = script
        self.controller.load_script(script, session_id=session_id)
        controller_state = self.controller.start(start_slide=start_slide)
        self.status = AgentStatus.RUNNING
        self.record_event(
            "presentation_start",
            {
                "topic": topic,
                "session_id": session_id,
                "start_slide": start_slide,
                "customer_info": customer_info,
            },
        )
        voice = await self.voice_service.synthesize(controller_state["script"])
        return {
            "topic": topic,
            "script": script,
            "voice": voice,
            "controller": controller_state,
            "status": self.status.value,
        }

    async def create_script(
        self,
        topic: str,
        ppt_content: Optional[list] = None,
        customer_info: Optional[Dict[str, Any]] = None,
        knowledge_summary: str = "",
    ) -> str:
        return await self.script_generator.generate(
            ppt_content=ppt_content,
            customer_info=customer_info,
            knowledge_summary=knowledge_summary,
            topic=topic,
        )

    def next_slide(self) -> Dict[str, Any]:
        state = self.controller.next_slide()
        self.record_event("next_slide", state)
        return self._payload(state)

    def previous_slide(self) -> Dict[str, Any]:
        state = self.controller.previous_slide()
        self.record_event("previous_slide", state)
        return self._payload(state)

    def jump_to_slide(self, slide_number: int) -> Dict[str, Any]:
        state = self.controller.jump_to_slide(slide_number)
        self.record_event("jump_to_slide", state)
        return self._payload(state)

    def pause(self, reason: str = "manual_pause") -> Dict[str, Any]:
        super().pause(reason)
        state = self.controller.pause(reason)
        return self._payload(state)

    def interrupt(self, reason: str = "customer_question") -> Dict[str, Any]:
        super().interrupt(reason)
        state = self.controller.interrupt(reason)
        return self._payload(state)

    def resume_presentation(self) -> Dict[str, Any]:
        super().resume()
        state = self.controller.resume()
        return self._payload(state)

    def stop(self) -> Dict[str, Any]:
        self.status = AgentStatus.COMPLETED
        state = self.controller.stop()
        self.record_event("presentation_stop", state)
        return self._payload(state)

    async def handle_customer_reaction(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        reaction = payload.get("reaction") if isinstance(payload.get("reaction"), dict) else payload
        state = self.controller.adjust_pace(reaction)
        current_step = self.controller.current_step()
        if current_step and state["pace"] == "slow":
            adapted = await self.script_generator.adapt_script(
                current_step.script,
                customer_reaction=reaction,
                current_slide=current_step.slide_number,
            )
            current_step.script = adapted
            state = self.controller.snapshot()
        self.record_event("customer_reaction", state)
        return self._payload(state)

    def status_payload(self) -> Dict[str, Any]:
        return self._payload(self.controller.snapshot())

    def _payload(self, controller_state: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "topic": controller_state.get("title") or "智售通产品宣讲",
            "script": controller_state.get("script") or self.current_script,
            "controller": controller_state,
            "status": controller_state.get("status", self.status.value),
            "agent": self.snapshot(),
        }

