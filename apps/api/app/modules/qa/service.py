from collections.abc import AsyncGenerator

from sqlalchemy.orm import Session

from app.core.config import Settings
from app.integrations.qwen import QwenClient
from app.models.entities import Message
from app.models.schemas import ChatRequest, ChatStreamEvent
from app.modules.rag.service import RagService


class QAService:
    def __init__(self, settings: Settings, db: Session):
        self.settings = settings
        self.db = db
        self.rag = RagService(settings, db)
        self.qwen = QwenClient(settings)

    async def stream_answer(self, request: ChatRequest) -> AsyncGenerator[ChatStreamEvent, None]:
        references = await self.rag.retrieve(request.question)
        context = "\n".join(f"- {item.preview}" for item in references) or "暂无命中的本地知识片段。"
        system_prompt = (
            "你是智售通 AI数字人售前终端，回答要专业、简洁、面向B2B售前。"
            "优先引用知识库上下文，无法确认时说明需要进一步核实。"
        )
        user_prompt = f"问题：{request.question}\n\n知识库上下文：\n{context}"
        answer = await self.qwen.complete(system_prompt, user_prompt)

        self.db.add(Message(session_id=request.session_id, role="user", content=request.question))
        self.db.add(Message(session_id=request.session_id, role="assistant", content=answer))
        self.db.commit()

        yield ChatStreamEvent(type="references", content="", references=references)
        for chunk in self._chunk_answer(answer):
            yield ChatStreamEvent(type="delta", content=chunk, references=[])
        yield ChatStreamEvent(type="done", content="", references=[])

    def _chunk_answer(self, answer: str, size: int = 36) -> list[str]:
        return [answer[index : index + size] for index in range(0, len(answer), size)]

