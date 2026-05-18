from fastapi import APIRouter, Depends

from app.dependencies import get_voice_service
from app.models.voice import SpeechSynthesisRequest, SpeechSynthesisResponse, VoiceStyleProfile
from app.services.voice_service import VoiceService


router = APIRouter(prefix="/voice", tags=["Voice"])


@router.get("/styles", response_model=list[VoiceStyleProfile])
async def voice_styles(
    voice_service: VoiceService = Depends(get_voice_service),
) -> list[VoiceStyleProfile]:
    return [VoiceStyleProfile(**item) for item in voice_service.voice_styles()]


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
        style_id=payload.style_id,
        pitch=payload.pitch,
    )
    return SpeechSynthesisResponse(**result)
