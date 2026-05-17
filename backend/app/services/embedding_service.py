import hashlib
import math
from typing import Iterable, List, Optional

import httpx

from app.config import Settings


class DashScopeEmbeddingService:
    """通义千问 text-embedding-v3 向量嵌入服务。

    优先调用 DashScope OpenAI-compatible embeddings API；未配置 API Key 或调用失败时，
    使用确定性的本地哈希向量作为离线 fallback，保证 Docker/MVP 环境仍可检索。
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: str = "text-embedding-v3",
        base_url: str = "https://dashscope.aliyuncs.com/compatible-mode/v1",
        dimension: int = 1024,
        timeout_seconds: int = 30,
    ):
        self.api_key = api_key or ""
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.dimension = dimension
        self.timeout_seconds = timeout_seconds

    @classmethod
    def from_settings(cls, settings: Settings) -> "DashScopeEmbeddingService":
        return cls(
            api_key=settings.DASHSCOPE_API_KEY,
            model=settings.EMBEDDING_MODEL,
            base_url=settings.DASHSCOPE_BASE_URL,
            dimension=settings.EMBEDDING_DIMENSION,
            timeout_seconds=settings.EXTERNAL_API_TIMEOUT_SECONDS,
        )

    async def embed_query(self, text: str) -> List[float]:
        vectors = await self.embed_documents([text])
        return vectors[0] if vectors else self._local_embedding(text)

    async def embed_documents(self, texts: Iterable[str]) -> List[List[float]]:
        clean_texts = [text.strip() for text in texts if text and text.strip()]
        if not clean_texts:
            return []
        if not self.api_key:
            return [self._local_embedding(text) for text in clean_texts]

        payload = {"model": self.model, "input": clean_texts}
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                response = await client.post(f"{self.base_url}/embeddings", json=payload, headers=headers)
                response.raise_for_status()
                data = response.json()
                return [item["embedding"] for item in sorted(data["data"], key=lambda item: item["index"])]
        except Exception:
            return [self._local_embedding(text) for text in clean_texts]

    def _local_embedding(self, text: str) -> List[float]:
        vector = [0.0] * self.dimension
        for token in self._tokens(text):
            digest = hashlib.sha256(token.encode("utf-8")).digest()
            index = int.from_bytes(digest[:4], "big") % self.dimension
            sign = 1.0 if digest[4] % 2 == 0 else -1.0
            vector[index] += sign

        norm = math.sqrt(sum(value * value for value in vector)) or 1.0
        return [value / norm for value in vector]

    def _tokens(self, text: str) -> List[str]:
        normalized = text.lower().replace("，", " ").replace("。", " ").replace("？", " ").replace("?", " ")
        words = [word for word in normalized.split() if word]
        if words:
            return words
        return [normalized[index : index + 2] for index in range(max(1, len(normalized) - 1))]

