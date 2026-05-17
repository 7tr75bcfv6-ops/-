from typing import Any, Dict, List, Optional
from uuid import uuid4

from app.config import Settings


class PineconeVectorStore:
    """Pinecone 向量存储封装。

    未配置 Pinecone API Key 时进入 disabled 状态，调用方可自动 fallback 到 SQLite 检索。
    """

    def __init__(
        self,
        api_key: Optional[str],
        index_name: str,
        dimension: int = 1024,
        environment: str = "",
        namespace: str = "default",
    ):
        self.api_key = api_key or ""
        self.index_name = index_name
        self.dimension = dimension
        self.environment = environment
        self.namespace = namespace
        self._index = None

    @classmethod
    def from_settings(cls, settings: Settings) -> "PineconeVectorStore":
        return cls(
            api_key=settings.PINECONE_API_KEY,
            index_name=settings.PINECONE_INDEX,
            dimension=settings.EMBEDDING_DIMENSION,
            environment=settings.PINECONE_ENVIRONMENT,
            namespace=settings.PINECONE_NAMESPACE,
        )

    @property
    def enabled(self) -> bool:
        return bool(self.api_key and self.index_name)

    def ensure_index(self) -> Any:
        if not self.enabled:
            return None
        if self._index is not None:
            return self._index

        from pinecone import Pinecone, ServerlessSpec

        client = Pinecone(api_key=self.api_key)
        index_list = client.list_indexes()
        if hasattr(index_list, "names"):
            existing = set(index_list.names())
        else:
            existing = {item["name"] for item in index_list}
        if self.index_name not in existing:
            cloud, region = self._serverless_location()
            client.create_index(
                name=self.index_name,
                dimension=self.dimension,
                metric="cosine",
                spec=ServerlessSpec(cloud=cloud, region=region),
            )
        self._index = client.Index(self.index_name)
        return self._index

    async def aadd_texts(
        self,
        texts: List[str],
        embeddings: List[List[float]],
        metadatas: List[Dict[str, Any]],
        ids: Optional[List[str]] = None,
    ) -> List[str]:
        if not texts:
            return []

        vector_ids = ids or [str(uuid4()) for _ in texts]
        if not self.enabled:
            return vector_ids

        index = self.ensure_index()
        vectors = []
        for vector_id, text, embedding, metadata in zip(vector_ids, texts, embeddings, metadatas):
            vectors.append(
                {
                    "id": vector_id,
                    "values": embedding,
                    "metadata": {**metadata, "content": text},
                }
            )
        index.upsert(vectors=vectors, namespace=self.namespace)
        return vector_ids

    async def asimilarity_search_by_vector(
        self,
        embedding: List[float],
        k: int = 5,
        filter: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        if not self.enabled:
            return []

        index = self.ensure_index()
        response = index.query(
            vector=embedding,
            top_k=k,
            include_metadata=True,
            namespace=self.namespace,
            filter=filter,
        )
        matches = response.get("matches", []) if isinstance(response, dict) else getattr(response, "matches", [])
        return [self._normalize_match(match) for match in matches]

    def _normalize_match(self, match: Any) -> Dict[str, Any]:
        if isinstance(match, dict):
            metadata = match.get("metadata") or {}
            return {
                "id": match.get("id", ""),
                "score": float(match.get("score") or 0),
                "content": metadata.get("content", ""),
                "metadata": metadata,
            }

        metadata = getattr(match, "metadata", {}) or {}
        return {
            "id": getattr(match, "id", ""),
            "score": float(getattr(match, "score", 0) or 0),
            "content": metadata.get("content", ""),
            "metadata": metadata,
        }

    def _serverless_location(self) -> tuple[str, str]:
        raw = (self.environment or "aws/us-east-1").replace(":", "/")
        if "/" in raw:
            cloud, region = raw.split("/", 1)
            return cloud or "aws", region or "us-east-1"
        return "aws", raw or "us-east-1"
