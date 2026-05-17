from app.core.config import Settings
from app.integrations.xfyun import XfyunSpeechClient
from app.models.schemas import SpeechTextResponse


class SpeechService:
    def __init__(self, settings: Settings):
        self.client = XfyunSpeechClient(settings)

    async def tts(self, text: str, voice: str) -> SpeechTextResponse:
        result = await self.client.synthesize(text, voice)
        return SpeechTextResponse(
            audio_url=result["audio_url"],
            subtitle=result["subtitle"] or text,
            mode=result["mode"] or "offline_text_only",
        )

