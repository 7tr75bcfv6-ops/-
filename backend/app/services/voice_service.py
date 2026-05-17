from __future__ import annotations

import hashlib
import re
from pathlib import Path

from app.config import Settings
from app.services.voice import XunFeiAPIError, XunFeiTTS


class VoiceService:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.audio_dir = settings.media_path / "tts"
        self.audio_dir.mkdir(parents=True, exist_ok=True)

    async def synthesize(
        self,
        text: str,
        *,
        rate: float = 1.0,
        volume: int = 72,
        voice: str = "xiaoyan",
    ) -> dict[str, str]:
        clean_text = self._clean_text(text)
        if not clean_text:
            return {"mode": "offline_text", "subtitle": "", "audio_url": ""}

        if not all([self.settings.XUNFEI_APP_ID, self.settings.XUNFEI_API_KEY, self.settings.XUNFEI_API_SECRET]):
            return {"mode": "offline_text", "subtitle": clean_text, "audio_url": ""}

        try:
            tts = XunFeiTTS(
                self.settings.XUNFEI_APP_ID,
                self.settings.XUNFEI_API_KEY,
                self.settings.XUNFEI_API_SECRET,
                voice=voice,
                speed=self._rate_to_speed(rate),
                volume=self._clamp(volume),
            )
            audio = await tts.synthesize(clean_text, as_wav=True)
        except (ImportError, XunFeiAPIError, OSError, ValueError):
            return {"mode": "offline_text", "subtitle": clean_text, "audio_url": ""}

        if not audio:
            return {"mode": "offline_text", "subtitle": clean_text, "audio_url": ""}

        filename = f"{hashlib.sha1(f'{voice}:{rate}:{volume}:{clean_text}'.encode('utf-8')).hexdigest()}.wav"
        target = self.audio_dir / filename
        target.write_bytes(audio)
        return {
            "mode": "xunfei_tts",
            "subtitle": clean_text,
            "audio_url": self._media_url(target),
        }

    async def transcribe(self, audio_bytes: bytes) -> str:
        if not audio_bytes:
            return ""
        if not all([self.settings.XUNFEI_APP_ID, self.settings.XUNFEI_API_KEY, self.settings.XUNFEI_API_SECRET]):
            return ""
        return ""

    def _clean_text(self, text: str) -> str:
        return re.sub(r"\s+", " ", text).strip()

    def _rate_to_speed(self, rate: float) -> int:
        return self._clamp(round(50 + (rate - 1.0) * 55))

    def _clamp(self, value: float | int, lower: int = 0, upper: int = 100) -> int:
        return max(lower, min(upper, int(value)))

    def _media_url(self, path: Path) -> str:
        relative = path.resolve().relative_to(self.settings.media_path.resolve())
        return f"{self.settings.MEDIA_URL_PREFIX}/{relative.as_posix()}"
