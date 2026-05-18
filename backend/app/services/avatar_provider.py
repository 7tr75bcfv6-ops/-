from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from app.models.narration import NarrationPlan
from app.services.voice_service import VoiceService


class AvatarProvider:
    """Interface for video-avatar render providers."""

    provider_name = "base"

    async def render(self, plan: NarrationPlan, plan_document: Dict[str, Any]) -> List[Dict[str, Any]]:
        raise NotImplementedError


class MockAvatarProvider(AvatarProvider):
    """Commercial-loop placeholder for future真人视频数字人 vendors."""

    provider_name = "mock"

    def __init__(self, voice_service: Optional[VoiceService] = None, voice_style_id: Optional[str] = None):
        self.voice_service = voice_service
        self.voice_style_id = voice_style_id

    async def render(self, plan: NarrationPlan, plan_document: Dict[str, Any]) -> List[Dict[str, Any]]:
        assets = []
        for segment in plan_document.get("segments", []):
            subtitle = str(segment.get("script", ""))
            voice_result = await self._synthesize(subtitle, plan.voice_style_id)
            assets.append(
                {
                    "segment_id": segment.get("id"),
                    "slide_index": segment.get("slide_index"),
                    "duration_seconds": segment.get("duration_seconds", 45),
                    "status": "ready",
                    "provider": self.provider_name,
                    "video_url": "mock://avatar/video/speaking",
                    "audio_url": voice_result.get("audio_url", ""),
                    "tts_mode": voice_result.get("mode", "offline_text"),
                    "voice": voice_result.get("voice", ""),
                    "voice_style_id": voice_result.get("style_id", self.voice_style_id or plan.voice_style_id),
                    "poster_url": "",
                    "subtitle": subtitle,
                    "avatar_action": segment.get("avatar_action", "speaking"),
                    "rendered_at": datetime.utcnow().isoformat() + "Z",
                }
            )
        return assets

    async def _synthesize(self, text: str, fallback_style_id: str) -> Dict[str, str]:
        if self.voice_service is None:
            return {"mode": "offline_text", "audio_url": "", "voice": "", "style_id": self.voice_style_id or fallback_style_id}
        return await self.voice_service.synthesize(text, style_id=self.voice_style_id or fallback_style_id)
