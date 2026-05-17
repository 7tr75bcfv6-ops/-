from __future__ import annotations

from typing import Optional

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.integrations.pinecone import PineconeClient
from app.models.entities import Document, KnowledgeChunk
from app.models.schemas import RagReference


class RagService:
    def __init__(self, settings: Settings, db: Session):
        self.settings = settings
        self.db = db
        self.pinecone = PineconeClient(settings)

    async def retrieve(self, query: str, top_k: Optional[int] = None) -> list[RagReference]:
        limit = top_k or self.settings.max_rag_hits
        local_hits = self._local_search(query, limit)
        if len(local_hits) >= limit or self.settings.offline_mode:
            return local_hits[:limit]

        online_hits = await self.pinecone.query(query, limit - len(local_hits))
        return [*local_hits, *online_hits][:limit]

    def _local_search(self, query: str, limit: int) -> list[RagReference]:
        keywords = self._keywords(query)
        if not keywords:
            return []

        stmt = (
            select(KnowledgeChunk, Document)
            .join(Document, KnowledgeChunk.document_id == Document.id)
            .where(or_(*(KnowledgeChunk.content.contains(keyword) for keyword in keywords)))
            .limit(limit)
        )
        rows = self.db.execute(stmt).all()
        return [
            RagReference(
                chunk_id=chunk.id,
                document_title=document.title,
                score=0.72,
                preview=chunk.content[:180],
            )
            for chunk, document in rows
        ]

    def chunk_text(self, text: str, size: int = 800) -> list[str]:
        clean = text.strip()
        if not clean:
            return []
        return [clean[index : index + size] for index in range(0, len(clean), size)]

    def _keywords(self, query: str) -> list[str]:
        clean = query.strip()
        if not clean:
            return []

        domain_terms = ["离线", "在线", "知识库", "PPT", "数字人", "会议", "纪要", "预算", "语音", "问答"]
        hits = [term for term in domain_terms if term in clean]
        words = [word for word in clean.replace("？", " ").replace("?", " ").split() if len(word) >= 2]
        return list(dict.fromkeys([*hits, *words, clean[:16]]))
