from fastapi import APIRouter, Depends

from app.core.config import Settings, get_settings
from app.models.schemas import SpeechTextRequest, SpeechTextResponse
from app.modules.speech.service import SpeechService


router = APIRouter(prefix="/speech", tags=["speech"])


@router.post("/tts", response_model=SpeechTextResponse)
async def text_to_speech(
    request: SpeechTextRequest,
    settings: Settings = Depends(get_settings),
) -> SpeechTextResponse:
    return await SpeechService(settings).tts(request.text, request.voice)

