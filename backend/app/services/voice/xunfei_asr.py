from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import AsyncIterable, AsyncIterator
from dataclasses import dataclass
from typing import Any, List, Optional, Union

try:
    import websockets
except ImportError:  # pragma: no cover - dependency is installed in runtime images
    websockets = None

from .audio_utils import (
    XunFeiAPIError,
    chunk_bytes,
    ensure_pcm16k_mono,
    generate_xunfei_auth_url,
    pcm_to_base64,
    resample_pcm,
)

logger = logging.getLogger(__name__)


@dataclass
class ASRResult:
    text: str
    is_final: bool
    status: int
    sid: Optional[str] = None
    raw: Optional[dict[str, Any]] = None


class XunFeiASR:
    """Xunfei IAT realtime ASR client based on WebSocket."""

    def __init__(
        self,
        app_id: str,
        api_key: str,
        api_secret: str,
        *,
        ws_url: str = "wss://iat-api.xfyun.cn/v2/iat",
        chunk_size: int = 1280,
        chunk_interval: float = 0.04,
        vad_eos: int = 5000,
        connect_timeout: int = 10,
        receive_timeout: int = 30,
    ):
        if not all([app_id, api_key, api_secret]):
            raise ValueError("Xunfei app_id, api_key and api_secret are required.")
        self.app_id = app_id
        self.api_key = api_key
        self.api_secret = api_secret
        self.ws_url = ws_url
        self.chunk_size = chunk_size
        self.chunk_interval = chunk_interval
        self.vad_eos = vad_eos
        self.connect_timeout = connect_timeout
        self.receive_timeout = receive_timeout

    def _generate_auth_url(self) -> str:
        """Generate authenticated WebSocket URL."""

        return generate_xunfei_auth_url(self.api_key, self.api_secret, self.ws_url)

    async def recognize(
        self,
        audio_data: bytes,
        sample_rate: int = 16000,
        *,
        input_format: str = "pcm",
    ) -> str:
        """Recognize a complete audio buffer and return final text."""

        pieces: List[str] = []
        async for result in self.recognize_stream(
            audio_data,
            sample_rate=sample_rate,
            input_format=input_format,
        ):
            if result.text:
                pieces.append(result.text)
        return "".join(pieces)

    async def recognize_stream(
        self,
        audio: Union[bytes, AsyncIterable[bytes]],
        sample_rate: int = 16000,
        *,
        input_format: str = "pcm",
    ) -> AsyncIterator[ASRResult]:
        """Stream audio to Xunfei and yield recognition fragments in realtime."""

        if websockets is None:
            raise ImportError("websockets package is required. Install it with `pip install websockets`.")

        auth_url = self._generate_auth_url()
        async with websockets.connect(auth_url, open_timeout=self.connect_timeout, max_size=8 * 1024 * 1024) as ws:
            sender = asyncio.create_task(self._send_audio(ws, audio, sample_rate, input_format))
            try:
                async for result in self._receive_results(ws):
                    yield result
                    if result.is_final:
                        break
            finally:
                if not sender.done():
                    sender.cancel()
                try:
                    await sender
                except asyncio.CancelledError:
                    pass

    async def _send_audio(
        self,
        ws: Any,
        audio: Union[bytes, AsyncIterable[bytes]],
        sample_rate: int,
        input_format: str,
    ) -> None:
        if isinstance(audio, bytes):
            if input_format == "pcm":
                pcm = resample_pcm(audio, source_sample_rate=sample_rate, target_sample_rate=16000)
            else:
                pcm = ensure_pcm16k_mono(audio, input_format)
            sample_rate = 16000
            chunks = list(chunk_bytes(pcm, self.chunk_size))
            if not chunks:
                await ws.send(json.dumps(self._build_frame(0, b"", sample_rate)))
                await ws.send(json.dumps(self._build_frame(2, b"", sample_rate)))
                return
            if len(chunks) == 1:
                await ws.send(json.dumps(self._build_frame(0, chunks[0], sample_rate)))
                await asyncio.sleep(self.chunk_interval)
                await ws.send(json.dumps(self._build_frame(2, b"", sample_rate)))
                return
            for index, chunk in enumerate(chunks):
                status = 0 if index == 0 else 2 if index == len(chunks) - 1 else 1
                await ws.send(json.dumps(self._build_frame(status, chunk, sample_rate)))
                await asyncio.sleep(self.chunk_interval)
            return

        first = True
        async for chunk in audio:
            if not chunk:
                continue
            await ws.send(json.dumps(self._build_frame(0 if first else 1, chunk, sample_rate)))
            first = False
            await asyncio.sleep(self.chunk_interval)
        await ws.send(json.dumps(self._build_frame(2, b"", sample_rate)))

    async def _receive_results(self, ws: Any) -> AsyncIterator[ASRResult]:
        while True:
            try:
                message = await asyncio.wait_for(ws.recv(), timeout=self.receive_timeout)
            except asyncio.TimeoutError as exc:
                raise XunFeiAPIError("Timed out waiting for Xunfei ASR response.") from exc

            payload = json.loads(message)
            code = payload.get("code", 0)
            sid = payload.get("sid")
            if code != 0:
                raise XunFeiAPIError(payload.get("message", "Xunfei ASR returned an error."), code=code, sid=sid)

            data = payload.get("data") or {}
            status = int(data.get("status", 0))
            text = self._extract_text(data.get("result") or {})
            yield ASRResult(text=text, is_final=status == 2, status=status, sid=sid, raw=payload)
            if status == 2:
                break

    def _build_frame(self, status: int, audio: bytes, sample_rate: int) -> dict[str, Any]:
        frame: dict[str, Any] = {
            "data": {
                "status": status,
                "format": f"audio/L16;rate={sample_rate}",
                "encoding": "raw",
                "audio": pcm_to_base64(audio),
            }
        }
        if status == 0:
            frame["common"] = {"app_id": self.app_id}
            frame["business"] = {
                "language": "zh_cn",
                "domain": "iat",
                "accent": "mandarin",
                "vad_eos": self.vad_eos,
            }
        return frame

    def _extract_text(self, result: dict[str, Any]) -> str:
        words = []
        for ws_item in result.get("ws", []):
            for candidate in ws_item.get("cw", []):
                word = candidate.get("w")
                if word:
                    words.append(word)
        return "".join(words)
