from __future__ import annotations

from typing import Optional

from app.core.config import Settings


class XfyunSpeechClient:
    def __init__(self, settings: Settings):
        self.settings = settings

    async def synthesize(self, text: str, voice: str) -> dict[str, Optional[str]]:
        if self.settings.offline_mode or not self.settings.xfyun_api_key:
            return {"audio_url": None, "subtitle": text, "mode": "offline_text_only"}

        # Production wiring lives here: sign request, call Xunfei TTS, persist audio file.
        return {"audio_url": None, "subtitle": text, "mode": f"xfyun:{voice}"}

    async def transcribe(self, audio_bytes: bytes) -> str:
        if self.settings.offline_mode or not self.settings.xfyun_api_key:
            return ""
        return ""
