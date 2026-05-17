from __future__ import annotations

import audioop
import base64
import hashlib
import hmac
import io
import subprocess
import tempfile
import wave
from dataclasses import dataclass
from datetime import datetime
from email.utils import formatdate
from pathlib import Path
from typing import Iterable, Optional, Union
from urllib.parse import urlencode, urlparse


class XunFeiAPIError(RuntimeError):
    """Raised when Xunfei WebSocket API returns an error frame."""

    def __init__(self, message: str, code: Optional[int] = None, sid: Optional[str] = None):
        super().__init__(message)
        self.code = code
        self.sid = sid


class AudioFormatError(ValueError):
    """Raised when audio data cannot be converted by local utilities."""


@dataclass
class AudioInfo:
    sample_rate: int
    channels: int
    sample_width: int
    frame_count: int
    duration_seconds: float


def generate_xunfei_auth_url(api_key: str, api_secret: str, ws_url: str) -> str:
    """Generate Xunfei HMAC-SHA256 authenticated WebSocket URL.

    The signing format follows Xunfei WebAPI docs:
    host + date + request-line are signed and packed into the authorization
    query parameter together with date and host.
    """

    parsed = urlparse(ws_url)
    host = parsed.netloc
    path = parsed.path or "/"
    date = formatdate(timeval=None, localtime=False, usegmt=True)
    signature_origin = f"host: {host}\ndate: {date}\nGET {path} HTTP/1.1"
    signature_sha = hmac.new(
        api_secret.encode("utf-8"),
        signature_origin.encode("utf-8"),
        digestmod=hashlib.sha256,
    ).digest()
    signature = base64.b64encode(signature_sha).decode("utf-8")
    authorization_origin = (
        f'api_key="{api_key}", algorithm="hmac-sha256", headers="host date request-line", '
        f'signature="{signature}"'
    )
    authorization = base64.b64encode(authorization_origin.encode("utf-8")).decode("utf-8")
    query = urlencode({"authorization": authorization, "date": date, "host": host})
    return f"{ws_url}?{query}"


def chunk_bytes(data: bytes, chunk_size: int) -> Iterable[bytes]:
    if chunk_size <= 0:
        raise ValueError("chunk_size must be greater than zero.")
    for index in range(0, len(data), chunk_size):
        yield data[index : index + chunk_size]


def pcm_to_base64(audio: bytes) -> str:
    return base64.b64encode(audio).decode("utf-8")


def base64_to_bytes(audio: str) -> bytes:
    return base64.b64decode(audio.encode("utf-8"))


def read_wav_info(wav_data: bytes) -> AudioInfo:
    try:
        with wave.open(io.BytesIO(wav_data), "rb") as wav_file:
            frame_count = wav_file.getnframes()
            sample_rate = wav_file.getframerate()
            channels = wav_file.getnchannels()
            sample_width = wav_file.getsampwidth()
            duration = frame_count / sample_rate if sample_rate else 0.0
            return AudioInfo(
                sample_rate=sample_rate,
                channels=channels,
                sample_width=sample_width,
                frame_count=frame_count,
                duration_seconds=duration,
            )
    except wave.Error as exc:
        raise AudioFormatError(f"Invalid WAV audio: {exc}") from exc


def wav_to_pcm(
    wav_data: bytes,
    *,
    target_sample_rate: Optional[int] = None,
    target_channels: int = 1,
    target_sample_width: int = 2,
) -> bytes:
    """Convert WAV data to raw PCM.

    Supports mono/stereo, sample-width conversion and basic resampling through
    Python's audioop. For MP3/AAC/Opus, use convert_with_ffmpeg.
    """

    try:
        with wave.open(io.BytesIO(wav_data), "rb") as wav_file:
            source_channels = wav_file.getnchannels()
            source_sample_width = wav_file.getsampwidth()
            source_sample_rate = wav_file.getframerate()
            pcm = wav_file.readframes(wav_file.getnframes())
    except wave.Error as exc:
        raise AudioFormatError(f"Invalid WAV audio: {exc}") from exc

    if source_channels != target_channels:
        if target_channels == 1 and source_channels == 2:
            pcm = audioop.tomono(pcm, source_sample_width, 0.5, 0.5)
        elif target_channels == 2 and source_channels == 1:
            pcm = audioop.tostereo(pcm, source_sample_width, 1.0, 1.0)
        else:
            raise AudioFormatError(f"Unsupported channel conversion: {source_channels} -> {target_channels}")
        source_channels = target_channels

    if source_sample_width != target_sample_width:
        pcm = audioop.lin2lin(pcm, source_sample_width, target_sample_width)
        source_sample_width = target_sample_width

    if target_sample_rate and source_sample_rate != target_sample_rate:
        pcm, _ = audioop.ratecv(
            pcm,
            source_sample_width,
            source_channels,
            source_sample_rate,
            target_sample_rate,
            None,
        )

    return pcm


def pcm_to_wav(
    pcm_data: bytes,
    *,
    sample_rate: int = 16000,
    channels: int = 1,
    sample_width: int = 2,
) -> bytes:
    with tempfile.NamedTemporaryFile(suffix=".wav") as temp_file:
        with wave.open(temp_file.name, "wb") as wav_file:
            wav_file.setnchannels(channels)
            wav_file.setsampwidth(sample_width)
            wav_file.setframerate(sample_rate)
            wav_file.writeframes(pcm_data)
        temp_file.seek(0)
        return temp_file.read()


def resample_pcm(
    pcm_data: bytes,
    *,
    source_sample_rate: int,
    target_sample_rate: int = 16000,
    channels: int = 1,
    sample_width: int = 2,
) -> bytes:
    if source_sample_rate == target_sample_rate:
        return pcm_data
    converted, _ = audioop.ratecv(
        pcm_data,
        sample_width,
        channels,
        source_sample_rate,
        target_sample_rate,
        None,
    )
    return converted


def normalize_pcm_volume(pcm_data: bytes, sample_width: int = 2, target_peak: float = 0.92) -> bytes:
    """Normalize PCM volume by peak amplitude without clipping."""

    if not pcm_data:
        return pcm_data
    max_possible = float((1 << (8 * sample_width - 1)) - 1)
    current_peak = audioop.max(pcm_data, sample_width)
    if current_peak <= 0:
        return pcm_data
    factor = min(target_peak * max_possible / current_peak, 4.0)
    return audioop.mul(pcm_data, sample_width, factor)


def ensure_pcm16k_mono(audio_data: bytes, input_format: str = "pcm") -> bytes:
    """Return raw 16kHz mono 16-bit PCM suitable for Xunfei IAT.

    input_format supports "pcm" and "wav" without external dependencies.
    Other formats are handled through ffmpeg if available.
    """

    normalized_format = input_format.lower().strip(".")
    if normalized_format in {"pcm", "raw"}:
        return audio_data
    if normalized_format == "wav":
        return wav_to_pcm(audio_data, target_sample_rate=16000, target_channels=1, target_sample_width=2)
    return convert_with_ffmpeg(audio_data, input_format=normalized_format, output_format="s16le", sample_rate=16000)


def convert_with_ffmpeg(
    audio_data: bytes,
    *,
    input_format: str,
    output_format: str,
    sample_rate: int = 16000,
    channels: int = 1,
) -> bytes:
    """Convert audio via ffmpeg when it is installed on the host."""

    ffmpeg_cmd = [
        "ffmpeg",
        "-hide_banner",
        "-loglevel",
        "error",
        "-f",
        input_format,
        "-i",
        "pipe:0",
        "-ac",
        str(channels),
        "-ar",
        str(sample_rate),
        "-f",
        output_format,
        "pipe:1",
    ]
    try:
        result = subprocess.run(
            ffmpeg_cmd,
            input=audio_data,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
    except FileNotFoundError as exc:
        raise AudioFormatError("ffmpeg is required for this audio conversion but is not installed.") from exc

    if result.returncode != 0:
        message = result.stderr.decode("utf-8", errors="ignore").strip()
        raise AudioFormatError(f"ffmpeg conversion failed: {message}")
    return result.stdout


def save_audio_file(data: bytes, path: Union[str, Path]) -> Path:
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(data)
    return output_path


def utc_now_iso() -> str:
    return datetime.utcnow().isoformat(timespec="seconds") + "Z"
