from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Optional

from app.config import Settings
from app.services.voice import XunFeiAPIError, XunFeiTTS


VOICE_STYLES = {
    "professional_consultant": {
        "id": "professional_consultant",
        "name": "专业顾问",
        "description": "正式、清晰、可信，适合标准售前宣讲。",
        "voice": "xiaoyan",
        "rate": 1.0,
        "speed": 52,
        "pitch": 50,
        "volume": 74,
    },
    "tech_presenter": {
        "id": "tech_presenter",
        "name": "科技讲解",
        "description": "节奏更利落，突出架构、集成和技术价值。",
        "voice": "aisjiuxu",
        "rate": 1.08,
        "speed": 58,
        "pitch": 54,
        "volume": 72,
    },
    "warm_service": {
        "id": "warm_service",
        "name": "温和服务",
        "description": "亲和、耐心，适合接待、引导和客户答疑。",
        "voice": "xiaoyan",
        "rate": 0.94,
        "speed": 46,
        "pitch": 48,
        "volume": 70,
    },
    "senior_expert": {
        "id": "senior_expert",
        "name": "沉稳专家",
        "description": "稳重、有判断力，适合高层汇报和关键异议处理。",
        "voice": "aisxping",
        "rate": 0.9,
        "speed": 43,
        "pitch": 44,
        "volume": 76,
    },
}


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
        style_id: Optional[str] = None,
        pitch: Optional[int] = None,
    ) -> dict[str, str]:
        clean_text = self._clean_text(text)
        if not clean_text:
            return {"mode": "offline_text", "subtitle": "", "audio_url": "", "voice": voice, "style_id": style_id or ""}

        profile = self.voice_style(style_id or voice)
        if profile:
            voice = str(profile["voice"])
            rate = float(profile["rate"] if rate == 1.0 else rate)
            volume = int(profile["volume"] if volume == 72 else volume)
            pitch = int(profile["pitch"] if pitch is None else pitch)
            style_id = str(profile["id"])

        if not all([self.settings.XUNFEI_APP_ID, self.settings.XUNFEI_API_KEY, self.settings.XUNFEI_API_SECRET]):
            return {"mode": "offline_text", "subtitle": clean_text, "audio_url": "", "voice": voice, "style_id": style_id or ""}

        try:
            tts = XunFeiTTS(
                self.settings.XUNFEI_APP_ID,
                self.settings.XUNFEI_API_KEY,
                self.settings.XUNFEI_API_SECRET,
                voice=voice,
                speed=int(profile["speed"]) if profile and rate == float(profile["rate"]) else self._rate_to_speed(rate),
                volume=self._clamp(volume),
                pitch=self._clamp(pitch if pitch is not None else 50),
            )
            audio = await tts.synthesize(clean_text, as_wav=True)
        except (ImportError, XunFeiAPIError, OSError, ValueError):
            return {"mode": "offline_text", "subtitle": clean_text, "audio_url": "", "voice": voice, "style_id": style_id or ""}

        if not audio:
            return {"mode": "offline_text", "subtitle": clean_text, "audio_url": "", "voice": voice, "style_id": style_id or ""}

        filename = f"{hashlib.sha1(f'{voice}:{style_id}:{rate}:{volume}:{pitch}:{clean_text}'.encode('utf-8')).hexdigest()}.wav"
        target = self.audio_dir / filename
        target.write_bytes(audio)
        return {
            "mode": "xunfei_tts",
            "subtitle": clean_text,
            "audio_url": self._media_url(target),
            "voice": voice,
            "style_id": style_id or "",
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

    def voice_styles(self) -> list[dict[str, object]]:
        return list(VOICE_STYLES.values())

    def voice_style(self, style_id: Optional[str]) -> Optional[dict[str, object]]:
        if not style_id:
            return None
        return VOICE_STYLES.get(style_id)
