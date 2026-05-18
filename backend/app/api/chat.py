from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect

from app.agents.qa_agent import QAAgent
from app.dependencies import get_optional_user, get_qa_agent
from app.models.account import User
from app.models.chat import ChatHistoryResponse, ChatMessageRead, ChatRequest, ChatResponse


router = APIRouter(prefix="/chat", tags=["Chat"])
websocket_router = APIRouter(tags=["WebSocket"])


@router.post("", response_model=ChatResponse)
async def send_question(
    payload: ChatRequest,
    user: Optional[User] = Depends(get_optional_user),
    qa_agent: QAAgent = Depends(get_qa_agent),
) -> ChatResponse:
    if user is not None:
        payload.tenant_id = user.tenant_id
    return await qa_agent.answer(payload)


@router.get("/history", response_model=ChatHistoryResponse)
async def get_history(
    session_id: str = "default",
    limit: int = 50,
    user: Optional[User] = Depends(get_optional_user),
    qa_agent: QAAgent = Depends(get_qa_agent),
) -> ChatHistoryResponse:
    try:
        messages = qa_agent.history(session_id=session_id, limit=limit, tenant_id=user.tenant_id if user else None)
    except TypeError:
        messages = qa_agent.history(session_id=session_id, limit=limit)
    return ChatHistoryResponse(
        session_id=session_id,
        messages=[ChatMessageRead.model_validate(message) for message in messages],
    )


@websocket_router.websocket("/ws/chat")
async def chat_websocket(
    websocket: WebSocket,
    qa_agent: QAAgent = Depends(get_qa_agent),
) -> None:
    await websocket.accept()
    await websocket.send_json({"type": "connected", "message": "智售通实时问答已连接"})

    try:
        while True:
            payload = await websocket.receive_json()
            request = ChatRequest(
                question=str(payload.get("question") or payload.get("text") or ""),
                session_id=str(payload.get("session_id") or "ws-default"),
                customer_id=payload.get("customer_id"),
                tenant_id=payload.get("tenant_id"),
            )
            await websocket.send_json({"type": "thinking", "session_id": request.session_id})
            response = await qa_agent.answer(request)

            for chunk in qa_agent.chunk_text(response.answer):
                await websocket.send_json(
                    {
                        "type": "delta",
                        "session_id": request.session_id,
                        "content": chunk,
                    }
                )

            await websocket.send_json(
                {
                    "type": "done",
                    "session_id": request.session_id,
                    "answer": response.answer,
                    "references": response.references,
                }
            )
    except WebSocketDisconnect:
        return
