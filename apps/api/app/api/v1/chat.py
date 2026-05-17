import json
from collections.abc import AsyncGenerator

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.models.schemas import ChatRequest
from app.modules.qa.service import QAService
from app.repositories.database import get_db


router = APIRouter(prefix="/chat", tags=["chat"])


@router.post("/stream")
async def stream_chat(
    request: ChatRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> StreamingResponse:
    service = QAService(settings, db)

    async def events() -> AsyncGenerator[str, None]:
        async for event in service.stream_answer(request):
            yield f"data: {json.dumps(event.model_dump(), ensure_ascii=False)}\n\n"

    return StreamingResponse(events(), media_type="text/event-stream")

