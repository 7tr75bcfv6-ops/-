from __future__ import annotations

import asyncio
import base64
import json
import logging
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any, Optional

try:
    import websockets
except ImportError:  # pragma: no cover - dependency is installed in runtime images
    websockets = None

from .audio_utils import XunFeiAPIError, generate_xunfei_auth_url, pcm_to_wav

logger = logging.getLogger(__name__)


@dataclass
class TTSChunk:
    audio: bytes
    is_final: bool
    status: int
    sid: Optional[str] = None
    ced: Optional[str] = None
    raw: Optional[dict[str, Any]] = None


class XunFeiTTS:
    """Xunfei online TTS client based on WebSocket streaming."""

    def __init__(
        self,
        app_id: str,
        api_key: str,
        api_secret: str,
        *,
        ws_url: str = "wss://tts-api.xfyun.cn/v2/tts",
        voice: str = "xiaoyan",
        sample_rate: int = 16000,
        audio_encoding: str = "raw",
        speed: int = 50,
        volume: int = 50,
        pitch: int = 50,
        connect_timeout: int = 10,
        receive_timeout: int = 30,
    ):
        if not all([app_id, api_key, api_secret]):
            raise ValueError("Xunfei app_id, api_key and api_secret are required.")
        self.app_id = app_id
        self.api_key = api_key
        self.api_secret = api_secret
        self.ws_url = ws_url
        self.voice = voice
        self.sample_rate = sample_rate
        self.audio_encoding = audio_encoding
        self.speed = speed
        self.volume = volume
        self.pitch = pitch
        self.connect_timeout = connect_timeout
        self.receive_timeout = receive_timeout

    def _generate_auth_url(self) -> str:
        return generate_xunfei_auth_url(self.api_key, self.api_secret, self.ws_url)

    async def synthesize(
        self,
        text: str,
        *,
        voice: Optional[str] = None,
        speed: Optional[int] = None,
        volume: Optional[int] = None,
        pitch: Optional[int] = None,
        as_wav: bool = False,
    ) -> bytes:
        """Synthesize text and return audio bytes."""

        chunks = []
        async for chunk in self.synthesize_stream(
            text,
            voice=voice,
            speed=speed,
            volume=volume,
            pitch=pitch,
        ):
            if chunk.audio:
                chunks.append(chunk.audio)
        audio = b"".join(chunks)
        if as_wav and self.audio_encoding == "raw":
            return pcm_to_wav(audio, sample_rate=self.sample_rate, channels=1, sample_width=2)
        return audio

    async def synthesize_stream(
        self,
        text: str,
        *,
        voice: Optional[str] = None,
        speed: Optional[int] = None,
        volume: Optional[int] = None,
        pitch: Optional[int] = None,
    ) -> AsyncIterator[TTSChunk]:
        """Stream synthesized audio chunks."""

        if not text.strip():
            return
        if websockets is None:
            raise ImportError("websockets package is required. Install it with `pip install websockets`.")

        auth_url = self._generate_auth_url()
        request = self._build_request(
            text=text,
            voice=voice or self.voice,
            speed=self._clamp(speed if speed is not None else self.speed),
            volume=self._clamp(volume if volume is not None else self.volume),
            pitch=self._clamp(pitch if pitch is not None else self.pitch),
        )

        async with websockets.connect(auth_url, open_timeout=self.connect_timeout, max_size=8 * 1024 * 1024) as ws:
            await ws.send(json.dumps(request, ensure_ascii=False))
            async for chunk in self._receive_audio(ws):
                yield chunk
                if chunk.is_final:
                    break

    async def _receive_audio(self, ws: Any) -> AsyncIterator[TTSChunk]:
        while True:
            try:
                message = await asyncio.wait_for(ws.recv(), timeout=self.receive_timeout)
            except asyncio.TimeoutError as exc:
                raise XunFeiAPIError("Timed out waiting for Xunfei TTS response.") from exc

            payload = json.loads(message)
            code = payload.get("code", 0)
            sid = payload.get("sid")
            if code != 0:
                raise XunFeiAPIError(payload.get("message", "Xunfei TTS returned an error."), code=code, sid=sid)

            data = payload.get("data") or {}
            status = int(data.get("status", 0))
            audio_base64 = data.get("audio") or ""
            audio = base64.b64decode(audio_base64) if audio_base64 else b""
            yield TTSChunk(
                audio=audio,
                is_final=status == 2,
                status=status,
                sid=sid,
                ced=str(data.get("ced")) if data.get("ced") is not None else None,
                raw=payload,
            )
            if status == 2:
                break

    def _build_request(self, *, text: str, voice: str, speed: int, volume: int, pitch: int) -> dict[str, Any]:
        text_base64 = base64.b64encode(text.encode("utf-8")).decode("utf-8")
        return {
            "common": {"app_id": self.app_id},
            "business": {
                "aue": self.audio_encoding,
                "auf": f"audio/L16;rate={self.sample_rate}",
                "vcn": voice,
                "speed": speed,
                "volume": volume,
                "pitch": pitch,
                "tte": "UTF8",
            },
            "data": {
                "status": 2,
                "text": text_base64,
            },
        }

    def _clamp(self, value: int, lower: int = 0, upper: int = 100) -> int:
        return max(lower, min(upper, int(value)))
