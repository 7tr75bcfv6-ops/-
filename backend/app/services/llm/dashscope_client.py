from __future__ import annotations

import asyncio
import logging
import random
import re
import time
from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass, field
from typing import Any, Literal

try:
    import dashscope
    from dashscope import Generation
except ImportError:  # pragma: no cover - dependency is installed in runtime images
    dashscope = None
    Generation = None

logger = logging.getLogger(__name__)

MessageRole = Literal["system", "user", "assistant", "tool"]
RetryableStatusCodes = {408, 409, 425, 429, 500, 502, 503, 504}


MODEL_PRICING_PER_1K_TOKENS: dict[str, dict[str, float]] = {
    # Prices are RMB estimates and intentionally configurable at call sites.
    "qwen-turbo": {"input": 0.0003, "output": 0.0006},
    "qwen-plus": {"input": 0.0008, "output": 0.002},
    "qwen-max": {"input": 0.038, "output": 0.114},
}


@dataclass
class ChatMessage:
    role: MessageRole
    content: str

    def to_dashscope(self) -> dict[str, str]:
        return {"role": self.role, "content": self.content}


@dataclass
class TokenUsage:
    input_tokens: int = 0
    output_tokens: int = 0
    total_tokens: int = 0

    @classmethod
    def from_response(cls, response: Any) -> "TokenUsage":
        usage = _get(response, "usage") or {}
        input_tokens = _int_from_usage(usage, "input_tokens", "prompt_tokens")
        output_tokens = _int_from_usage(usage, "output_tokens", "completion_tokens")
        total_tokens = _int_from_usage(usage, "total_tokens")
        if not total_tokens:
            total_tokens = input_tokens + output_tokens
        return cls(input_tokens=input_tokens, output_tokens=output_tokens, total_tokens=total_tokens)


@dataclass
class ChatResult:
    content: str
    model: str
    usage: TokenUsage
    cost_cny: float
    request_id: str | None = None
    finish_reason: str | None = None
    raw_response: Any = field(default=None, repr=False)


class DashScopeClientError(RuntimeError):
    """Raised when DashScope returns an error or the SDK call fails permanently."""

    def __init__(
        self,
        message: str,
        *,
        code: str | None = None,
        status_code: int | None = None,
        request_id: str | None = None,
    ):
        super().__init__(message)
        self.code = code
        self.status_code = status_code
        self.request_id = request_id


class DashScopeClient:
    """Async-friendly DashScope text generation client.

    The official DashScope Python SDK is synchronous, so public async methods
    execute SDK calls in a worker thread and keep FastAPI event loops responsive.
    """

    def __init__(
        self,
        api_key: str,
        model: str = "qwen-turbo",
        *,
        max_retries: int = 3,
        retry_base_delay: float = 0.6,
        timeout: int = 60,
        pricing_per_1k_tokens: dict[str, dict[str, float]] | None = None,
    ):
        if not api_key:
            raise ValueError("DashScope API key is required.")
        if dashscope is None or Generation is None:
            raise ImportError("dashscope package is required. Install it with `pip install dashscope`.")

        dashscope.api_key = api_key
        self.api_key = api_key
        self.model = model
        self.max_retries = max(1, max_retries)
        self.retry_base_delay = retry_base_delay
        self.timeout = timeout
        self.pricing_per_1k_tokens = pricing_per_1k_tokens or MODEL_PRICING_PER_1K_TOKENS

    async def chat(
        self,
        prompt: str,
        system_prompt: str | None = None,
        history: Sequence[dict[str, str] | ChatMessage] | None = None,
        temperature: float = 0.7,
        max_tokens: int = 2000,
        stream: bool = False,
    ) -> ChatResult | AsyncIterator[str]:
        messages = self._build_messages(prompt, system_prompt, history)

        if stream:
            return self._stream_chat(messages, temperature, max_tokens)
        return await self._sync_chat(messages, temperature, max_tokens)

    async def chat_stream(
        self,
        prompt: str,
        system_prompt: str | None = None,
        history: Sequence[dict[str, str] | ChatMessage] | None = None,
        temperature: float = 0.7,
        max_tokens: int = 2000,
    ) -> AsyncIterator[str]:
        messages = self._build_messages(prompt, system_prompt, history)
        async for chunk in self._stream_chat(messages, temperature, max_tokens):
            yield chunk

    async def complete(
        self,
        prompt: str,
        *,
        system_prompt: str | None = None,
        history: Sequence[dict[str, str] | ChatMessage] | None = None,
        temperature: float = 0.7,
        max_tokens: int = 2000,
    ) -> str:
        result = await self.chat(
            prompt=prompt,
            system_prompt=system_prompt,
            history=history,
            temperature=temperature,
            max_tokens=max_tokens,
            stream=False,
        )
        if not isinstance(result, ChatResult):
            raise DashScopeClientError("Unexpected streaming result for non-streaming completion.")
        return result.content

    async def _sync_chat(
        self,
        messages: list[dict[str, str]],
        temperature: float,
        max_tokens: int,
    ) -> ChatResult:
        response = await self._call_with_retries(
            stream=False,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
        )
        self._raise_for_error(response)
        content = self._extract_message_content(response)
        usage = self._usage_or_estimate(response, messages, content)
        return ChatResult(
            content=content,
            model=self.model,
            usage=usage,
            cost_cny=self.estimate_cost(usage, self.model),
            request_id=_str_or_none(_get(response, "request_id")),
            finish_reason=_str_or_none(self._extract_finish_reason(response)),
            raw_response=response,
        )

    async def _stream_chat(
        self,
        messages: list[dict[str, str]],
        temperature: float,
        max_tokens: int,
    ) -> AsyncIterator[str]:
        generator = await self._call_with_retries(
            stream=True,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
        )
        previous_text = ""

        for response in generator:
            self._raise_for_error(response)
            text = self._extract_message_content(response)
            if not text:
                continue

            # DashScope incremental_output=True normally returns deltas. If a
            # gateway returns cumulative text, this still prevents duplicates.
            if text.startswith(previous_text):
                delta = text[len(previous_text) :]
                previous_text = text
            else:
                delta = text
                previous_text += text

            if delta:
                yield delta
            await asyncio.sleep(0)

    async def _call_with_retries(
        self,
        *,
        stream: bool,
        messages: list[dict[str, str]],
        temperature: float,
        max_tokens: int,
    ) -> Any:
        last_error: Exception | None = None
        for attempt in range(1, self.max_retries + 1):
            try:
                response = await asyncio.to_thread(
                    Generation.call,
                    api_key=self.api_key,
                    model=self.model,
                    messages=messages,
                    result_format="message",
                    temperature=temperature,
                    max_tokens=max_tokens,
                    stream=stream,
                    incremental_output=stream,
                    timeout=self.timeout,
                )

                if stream:
                    return response

                status_code = _int_or_none(_get(response, "status_code"))
                if status_code and status_code in RetryableStatusCodes:
                    raise self._error_from_response(response)
                return response
            except Exception as exc:  # noqa: BLE001 - retry wrapper must catch SDK/network errors
                last_error = exc
                if attempt >= self.max_retries or not self._is_retryable(exc):
                    break
                delay = self._retry_delay(attempt)
                logger.warning("DashScope call failed; retrying in %.2fs: %s", delay, exc)
                await asyncio.sleep(delay)

        if isinstance(last_error, DashScopeClientError):
            raise last_error
        raise DashScopeClientError(f"DashScope call failed after {self.max_retries} attempts: {last_error}")

    def _build_messages(
        self,
        prompt: str,
        system_prompt: str | None,
        history: Sequence[dict[str, str] | ChatMessage] | None,
    ) -> list[dict[str, str]]:
        messages: list[dict[str, str]] = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        if history:
            for message in history:
                normalized = self._normalize_message(message)
                if normalized:
                    messages.append(normalized)
        messages.append({"role": "user", "content": prompt})
        return messages

    def _normalize_message(self, message: dict[str, str] | ChatMessage) -> dict[str, str] | None:
        if isinstance(message, ChatMessage):
            return message.to_dashscope()
        role = message.get("role")
        content = message.get("content")
        if role not in {"system", "user", "assistant", "tool"} or not content:
            return None
        return {"role": role, "content": content}

    def _raise_for_error(self, response: Any) -> None:
        status_code = _int_or_none(_get(response, "status_code"))
        if status_code in (None, 200):
            return
        raise self._error_from_response(response)

    def _error_from_response(self, response: Any) -> DashScopeClientError:
        status_code = _int_or_none(_get(response, "status_code"))
        code = _str_or_none(_get(response, "code"))
        message = _str_or_none(_get(response, "message")) or "DashScope API returned an error."
        request_id = _str_or_none(_get(response, "request_id"))
        return DashScopeClientError(message, code=code, status_code=status_code, request_id=request_id)

    def _is_retryable(self, error: Exception) -> bool:
        if isinstance(error, DashScopeClientError):
            return error.status_code in RetryableStatusCodes
        return True

    def _retry_delay(self, attempt: int) -> float:
        jitter = random.uniform(0, self.retry_base_delay)
        return self.retry_base_delay * (2 ** (attempt - 1)) + jitter

    def _extract_message_content(self, response: Any) -> str:
        choices = _get(_get(response, "output"), "choices") or []
        if not choices:
            return ""
        message = _get(choices[0], "message") or {}
        content = _get(message, "content")
        if isinstance(content, str):
            return content
        if isinstance(content, list):
            parts = []
            for item in content:
                text = _get(item, "text") or _get(item, "content")
                if text:
                    parts.append(str(text))
            return "".join(parts)
        return str(content or "")

    def _extract_finish_reason(self, response: Any) -> str | None:
        choices = _get(_get(response, "output"), "choices") or []
        if not choices:
            return None
        return _str_or_none(_get(choices[0], "finish_reason"))

    def _usage_or_estimate(
        self,
        response: Any,
        messages: Sequence[dict[str, str]],
        output_text: str,
    ) -> TokenUsage:
        usage = TokenUsage.from_response(response)
        if usage.total_tokens:
            return usage

        input_tokens = self.count_tokens(" ".join(message["content"] for message in messages))
        output_tokens = self.count_tokens(output_text)
        return TokenUsage(
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            total_tokens=input_tokens + output_tokens,
        )

    def count_tokens(self, text: str) -> int:
        """Approximate token count used when provider usage is unavailable."""

        if not text:
            return 0
        cjk_chars = len(re.findall(r"[\u4e00-\u9fff]", text))
        latin_words = len(re.findall(r"[A-Za-z0-9_]+", text))
        punctuation = len(re.findall(r"[^\w\s\u4e00-\u9fff]", text))
        return max(1, cjk_chars + latin_words + punctuation // 2)

    def estimate_cost(self, usage: TokenUsage, model: str | None = None) -> float:
        pricing = self.pricing_per_1k_tokens.get(model or self.model)
        if not pricing:
            return 0.0
        input_cost = usage.input_tokens / 1000 * pricing.get("input", 0.0)
        output_cost = usage.output_tokens / 1000 * pricing.get("output", 0.0)
        return round(input_cost + output_cost, 6)


def _get(obj: Any, key: str) -> Any:
    if obj is None:
        return None
    if isinstance(obj, dict):
        return obj.get(key)
    return getattr(obj, key, None)


def _int_from_usage(usage: Any, *keys: str) -> int:
    for key in keys:
        value = _get(usage, key)
        parsed = _int_or_none(value)
        if parsed is not None:
            return parsed
    return 0


def _int_or_none(value: Any) -> int | None:
    try:
        if value is None:
            return None
        return int(value)
    except (TypeError, ValueError):
        return None


def _str_or_none(value: Any) -> str | None:
    if value is None:
        return None
    return str(value)
