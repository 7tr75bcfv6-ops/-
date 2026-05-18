from typing import List, Optional

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models.knowledge import Knowledge, KnowledgeChunk, KnowledgeSearchResult
from app.services.embedding_service import DashScopeEmbeddingService
from app.services.vector_store import PineconeVectorStore


class RetrieverService:
    """混合检索服务：优先 Pinecone 向量检索，空结果时 fallback 到 SQLite 关键词检索。"""

    def __init__(
        self,
        db: Session,
        embedding_service: DashScopeEmbeddingService,
        vector_store: PineconeVectorStore,
    ):
        self.db = db
        self.embedding_service = embedding_service
        self.vector_store = vector_store

    async def search(self, query: str, k: int = 5, tenant_id: Optional[str] = None) -> List[KnowledgeSearchResult]:
        vector_results = await self._vector_search(query, k, tenant_id=tenant_id)
        if vector_results:
            return vector_results
        return self.local_search(query, k, tenant_id=tenant_id)

    async def _vector_search(self, query: str, k: int, tenant_id: Optional[str] = None) -> List[KnowledgeSearchResult]:
        if not self.vector_store.enabled:
            return []

        embedding = await self.embedding_service.embed_query(query)
        matches = await self.vector_store.asimilarity_search_by_vector(embedding, k=k)
        return [
            KnowledgeSearchResult(
                document_id=str(match["metadata"].get("knowledge_id") or match["metadata"].get("document_id") or ""),
                title=str(match["metadata"].get("title") or "未命名知识"),
                content=str(match.get("content") or match["metadata"].get("content") or ""),
                score=float(match.get("score") or 0),
            )
            for match in matches
            if (match.get("content") or match.get("metadata"))
            and (tenant_id is None or str(match["metadata"].get("tenant_id") or "default-tenant") == tenant_id)
        ]

    def local_search(self, query: str, k: int = 5, tenant_id: Optional[str] = None) -> List[KnowledgeSearchResult]:
        keywords = self._keywords(query)
        if not keywords:
            return []

        stmt = (
            select(Knowledge, KnowledgeChunk)
            .join(KnowledgeChunk, KnowledgeChunk.knowledge_id == Knowledge.id)
            .where(
                or_(
                    *(Knowledge.content.contains(keyword) for keyword in keywords),
                    *(Knowledge.title.contains(keyword) for keyword in keywords),
                    *(KnowledgeChunk.content.contains(keyword) for keyword in keywords),
                )
            )
            .limit(k)
        )
        if tenant_id:
            stmt = stmt.where(Knowledge.tenant_id == tenant_id)
        rows = self.db.execute(stmt).all()
        return [
            KnowledgeSearchResult(
                document_id=knowledge.id,
                title=knowledge.title,
                content=chunk.content,
                score=max(0.5, 0.95 - index * 0.08),
            )
            for index, (knowledge, chunk) in enumerate(rows)
        ]

    def _keywords(self, query: str) -> List[str]:
        normalized = query.strip()
        if not normalized:
            return []
        domain_terms = [
            "RAG",
            "rag",
            "检索",
            "向量",
            "嵌入",
            "分块",
            "离线",
            "在线",
            "知识库",
            "知识",
            "会议",
            "纪要",
            "数字人",
            "售前",
            "PPT",
            "客户",
            "成本",
            "方案",
        ]
        hits = [term for term in domain_terms if term in normalized]
        words = [word for word in normalized.replace("？", " ").replace("?", " ").split() if len(word) >= 2]
        grams = [normalized[index : index + 2] for index in range(max(0, len(normalized) - 1))]
        return list(dict.fromkeys([*hits, *words, *grams[:8], normalized[:16]]))
