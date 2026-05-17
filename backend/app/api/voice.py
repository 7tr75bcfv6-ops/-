from fastapi import APIRouter, Depends

from app.dependencies import get_voice_service
from app.models.voice import SpeechSynthesisRequest, SpeechSynthesisResponse
from app.services.voice_service import VoiceService


router = APIRouter(prefix="/voice", tags=["Voice"])


@router.post("/synthesize", response_model=SpeechSynthesisResponse)
async def synthesize_speech(
    payload: SpeechSynthesisRequest,
    voice_service: VoiceService = Depends(get_voice_service),
) -> SpeechSynthesisResponse:
    result = await voice_service.synthesize(
        payload.text,
        rate=payload.rate,
        volume=payload.volume,
        voice=payload.voice,
    )
    return SpeechSynthesisResponse(**result)
