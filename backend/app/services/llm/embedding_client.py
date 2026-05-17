from __future__ import annotations

import asyncio
import hashlib
import logging
import math
import random
import re
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

try:
    import dashscope
    from dashscope import TextEmbedding
except ImportError:  # pragma: no cover - dependency is installed in runtime images
    dashscope = None
    TextEmbedding = None

from .dashscope_client import DashScopeClientError

logger = logging.getLogger(__name__)

RetryableStatusCodes = {408, 409, 425, 429, 500, 502, 503, 504}


@dataclass
class EmbeddingResult:
    texts: list[str]
    embeddings: list[list[float]]
    model: str
    dimension: int
    token_count: int
    cost_cny: float
    request_id: str | None = None
    raw_response: Any = None


class DashScopeEmbeddingClient:
    """DashScope text-embedding-v3 client with retry and local fallback support."""

    def __init__(
        self,
        api_key: str,
        model: str = "text-embedding-v3",
        *,
        dimension: int = 1024,
        max_retries: int = 3,
        retry_base_delay: float = 0.5,
        timeout: int = 60,
        fallback_to_local: bool = True,
        price_per_1k_tokens: float = 0.0005,
    ):
        if not api_key:
            raise ValueError("DashScope API key is required.")
        if dashscope is None or TextEmbedding is None:
            raise ImportError("dashscope package is required. Install it with `pip install dashscope`.")

        dashscope.api_key = api_key
        self.api_key = api_key
        self.model = model
        self.dimension = dimension
        self.max_retries = max(1, max_retries)
        self.retry_base_delay = retry_base_delay
        self.timeout = timeout
        self.fallback_to_local = fallback_to_local
        self.price_per_1k_tokens = price_per_1k_tokens

    async def embed_query(self, text: str) -> list[float]:
        result = await self.embed_documents([text])
        return result.embeddings[0] if result.embeddings else self._local_embedding(text)

    async def embed_documents(self, texts: Iterable[str]) -> EmbeddingResult:
        clean_texts = [text.strip() for text in texts if text and text.strip()]
        if not clean_texts:
            return EmbeddingResult(
                texts=[],
                embeddings=[],
                model=self.model,
                dimension=self.dimension,
                token_count=0,
                cost_cny=0.0,
            )

        try:
            response = await self._call_with_retries(clean_texts)
            self._raise_for_error(response)
            embeddings = self._extract_embeddings(response)
            token_count = self._extract_token_count(response) or self.count_tokens(clean_texts)
            return EmbeddingResult(
                texts=clean_texts,
                embeddings=embeddings,
                model=self.model,
                dimension=self.dimension,
                token_count=token_count,
                cost_cny=self.estimate_cost(token_count),
                request_id=_str_or_none(_get(response, "request_id")),
                raw_response=response,
            )
        except Exception as exc:  # noqa: BLE001 - fallback is part of the client contract
            if not self.fallback_to_local:
                raise
            logger.warning("DashScope embedding failed; using local fallback vectors: %s", exc)
            token_count = self.count_tokens(clean_texts)
            return EmbeddingResult(
                texts=clean_texts,
                embeddings=[self._local_embedding(text) for text in clean_texts],
                model=f"{self.model}:local-fallback",
                dimension=self.dimension,
                token_count=token_count,
                cost_cny=0.0,
            )

    async def _call_with_retries(self, texts: list[str]) -> Any:
        last_error: Exception | None = None
        for attempt in range(1, self.max_retries + 1):
            try:
                response = await asyncio.to_thread(
                    TextEmbedding.call,
                    api_key=self.api_key,
                    model=self.model,
                    input=texts,
                    dimension=self.dimension,
                    timeout=self.timeout,
                )
                status_code = _int_or_none(_get(response, "status_code"))
                if status_code and status_code in RetryableStatusCodes:
                    raise self._error_from_response(response)
                return response
            except Exception as exc:  # noqa: BLE001 - retry wrapper must catch SDK/network errors
                last_error = exc
                if attempt >= self.max_retries or not self._is_retryable(exc):
                    break
                delay = self._retry_delay(attempt)
                logger.warning("DashScope embedding failed; retrying in %.2fs: %s", delay, exc)
                await asyncio.sleep(delay)

        if isinstance(last_error, DashScopeClientError):
            raise last_error
        raise DashScopeClientError(f"DashScope embedding failed after {self.max_retries} attempts: {last_error}")

    def _raise_for_error(self, response: Any) -> None:
        status_code = _int_or_none(_get(response, "status_code"))
        if status_code in (None, 200):
            return
        raise self._error_from_response(response)

    def _error_from_response(self, response: Any) -> DashScopeClientError:
        return DashScopeClientError(
            _str_or_none(_get(response, "message")) or "DashScope embedding API returned an error.",
            code=_str_or_none(_get(response, "code")),
            status_code=_int_or_none(_get(response, "status_code")),
            request_id=_str_or_none(_get(response, "request_id")),
        )

    def _extract_embeddings(self, response: Any) -> list[list[float]]:
        output = _get(response, "output") or {}
        embeddings = _get(output, "embeddings") or []
        sorted_items = sorted(
            embeddings,
            key=lambda item: _int_or_none(_get(item, "text_index")) or _int_or_none(_get(item, "index")) or 0,
        )
        vectors = []
        for item in sorted_items:
            vector = _get(item, "embedding") or []
            vectors.append([float(value) for value in vector])
        return vectors

    def _extract_token_count(self, response: Any) -> int:
        usage = _get(response, "usage") or {}
        total_tokens = _int_or_none(_get(usage, "total_tokens"))
        if total_tokens is not None:
            return total_tokens
        return _int_or_none(_get(usage, "input_tokens")) or 0

    def _is_retryable(self, error: Exception) -> bool:
        if isinstance(error, DashScopeClientError):
            return error.status_code in RetryableStatusCodes
        return True

    def _retry_delay(self, attempt: int) -> float:
        return self.retry_base_delay * (2 ** (attempt - 1)) + random.uniform(0, self.retry_base_delay)

    def count_tokens(self, texts: Iterable[str] | str) -> int:
        if isinstance(texts, str):
            texts = [texts]
        return sum(_approx_token_count(text) for text in texts)

    def estimate_cost(self, token_count: int) -> float:
        return round(token_count / 1000 * self.price_per_1k_tokens, 6)

    def _local_embedding(self, text: str) -> list[float]:
        vector = [0.0] * self.dimension
        for token in _tokens(text):
            digest = hashlib.sha256(token.encode("utf-8")).digest()
            index = int.from_bytes(digest[:4], "big") % self.dimension
            sign = 1.0 if digest[4] % 2 == 0 else -1.0
            vector[index] += sign

        norm = math.sqrt(sum(value * value for value in vector)) or 1.0
        return [value / norm for value in vector]


def _approx_token_count(text: str) -> int:
    if not text:
        return 0
    cjk_chars = len(re.findall(r"[\u4e00-\u9fff]", text))
    latin_words = len(re.findall(r"[A-Za-z0-9_]+", text))
    punctuation = len(re.findall(r"[^\w\s\u4e00-\u9fff]", text))
    return max(1, cjk_chars + latin_words + punctuation // 2)


def _tokens(text: str) -> list[str]:
    normalized = text.lower().replace("，", " ").replace("。", " ").replace("？", " ").replace("?", " ")
    words = [word for word in normalized.split() if word]
    if words:
        return words
    return [normalized[index : index + 2] for index in range(max(1, len(normalized) - 1))]


def _get(obj: Any, key: str) -> Any:
    if obj is None:
        return None
    if isinstance(obj, dict):
        return obj.get(key)
    return getattr(obj, key, None)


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
