from typing import Any, Dict, List, Optional

from fastapi import UploadFile
from sqlalchemy.orm import Session
from sqlalchemy import select

from app.config import Settings
from app.models.knowledge import Knowledge, KnowledgeChunk, KnowledgeSearchResult, KnowledgeUploadResponse
from app.services.document_processor import DocumentProcessor
from app.services.embedding_service import DashScopeEmbeddingService
from app.services.retriever import RetrieverService
from app.services.vector_store import PineconeVectorStore


class RAGService:
    """智售通知识库 RAG 核心服务。

    Pipeline:
    文档上传 -> 文档解析 -> 文本分块 -> 通义 embedding -> Pinecone 存储/检索
    -> 上下文构建 -> LLM 生成。

    服务可用两种方式初始化：
    - 生产/应用内：RAGService(db=db, settings=settings)
    - 独立测试：RAGService(pinecone_api_key, pinecone_index, dashscope_api_key)
    """

    def __init__(
        self,
        pinecone_api_key: Optional[str] = None,
        pinecone_index: Optional[str] = None,
        dashscope_api_key: Optional[str] = None,
        db: Optional[Session] = None,
        settings: Optional[Settings] = None,
    ):
        self.db = db
        self.settings = settings
        self.document_processor = DocumentProcessor(
            chunk_size=settings.RAG_CHUNK_SIZE if settings else 500,
            chunk_overlap=settings.RAG_CHUNK_OVERLAP if settings else 50,
        )
        self.embeddings = DashScopeEmbeddingService(
            api_key=dashscope_api_key if dashscope_api_key is not None else (settings.DASHSCOPE_API_KEY if settings else ""),
            model=settings.EMBEDDING_MODEL if settings else "text-embedding-v3",
            base_url=settings.DASHSCOPE_BASE_URL if settings else "https://dashscope.aliyuncs.com/compatible-mode/v1",
            dimension=settings.EMBEDDING_DIMENSION if settings else 1024,
            timeout_seconds=settings.EXTERNAL_API_TIMEOUT_SECONDS if settings else 30,
        )
        self.vectorstore = PineconeVectorStore(
            api_key=pinecone_api_key if pinecone_api_key is not None else (settings.PINECONE_API_KEY if settings else ""),
            index_name=pinecone_index if pinecone_index is not None else (settings.PINECONE_INDEX if settings else "zhishoutong"),
            dimension=settings.EMBEDDING_DIMENSION if settings else 1024,
            environment=settings.PINECONE_ENVIRONMENT if settings else "",
            namespace=settings.PINECONE_NAMESPACE if settings else "default",
        )
        self.retriever = RetrieverService(
            db=db,
            embedding_service=self.embeddings,
            vector_store=self.vectorstore,
        ) if db is not None else None

    async def add_document(self, content: str, metadata: Dict[str, Any]) -> List[str]:
        """添加文档到知识库，返回 chunk/vector ids。"""
        chunks = self.document_processor.split_text(content)
        if not chunks:
            return []

        knowledge = self._persist_knowledge(content=content, metadata=metadata, chunks=chunks)
        metadatas = [self._chunk_metadata(metadata, knowledge, index) for index, _ in enumerate(chunks)]
        embeddings = await self.embeddings.embed_documents(chunks)
        vector_ids = await self.vectorstore.aadd_texts(texts=chunks, embeddings=embeddings, metadatas=metadatas)

        if self.db is not None and knowledge is not None:
            for chunk, vector_id in zip(knowledge.chunks, vector_ids):
                chunk.vector_id = vector_id
            self.db.commit()
        return vector_ids

    async def search(self, query: str, k: int = 5, tenant_id: Optional[str] = None) -> List[KnowledgeSearchResult]:
        """检索相关文档。优先 Pinecone，失败或无 Key 时使用 SQLite fallback。"""
        if self.retriever is not None:
            return await self.retriever.search(query=query, k=k, tenant_id=tenant_id)

        embedding = await self.embeddings.embed_query(query)
        matches = await self.vectorstore.asimilarity_search_by_vector(embedding, k=k)
        return [
            KnowledgeSearchResult(
                document_id=str(match["metadata"].get("knowledge_id") or match["metadata"].get("document_id") or ""),
                title=str(match["metadata"].get("title") or "未命名知识"),
                content=str(match.get("content") or match["metadata"].get("content") or ""),
                score=float(match.get("score") or 0),
            )
            for match in matches
        ]

    async def build_context(self, query: str, max_tokens: int = 2000) -> str:
        """构建给 LLM 使用的上下文，使用粗略 token 预算控制长度。"""
        results = await self.search(query)
        context_parts = []
        total_tokens = 0
        for result in results:
            estimated_tokens = max(1, len(result.content) // 4)
            if total_tokens + estimated_tokens > max_tokens:
                break
            context_parts.append(result.content)
            total_tokens += estimated_tokens
        return "\n\n---\n\n".join(context_parts)

    async def upload(self, file: UploadFile, tenant_id: str = "default-tenant") -> KnowledgeUploadResponse:
        """上传并索引文档文件。"""
        if self.settings is None:
            raise RuntimeError("upload requires Settings for UPLOAD_DIR")

        filename, text, target, chunks = await self.document_processor.process_upload(file, self.settings.upload_path)
        vector_ids = await self.add_document(
            text,
            metadata={
                "title": filename,
                "tenant_id": tenant_id,
                "source_type": "upload",
                "file_path": str(target),
            },
        )
        return KnowledgeUploadResponse(
            document_id=self._latest_document_id(),
            title=filename,
            chunks=len(chunks),
            status="pinecone_indexed" if self.vectorstore.enabled else "local_indexed",
        )

    def create_document(
        self,
        title: str,
        content: str,
        source_type: str = "manual",
        file_path: Optional[str] = None,
        tenant_id: str = "default-tenant",
    ) -> Knowledge:
        """兼容现有知识库 API 的同步创建入口。"""
        if self.db is None:
            raise RuntimeError("create_document requires a database session")

        chunks = self.document_processor.split_text(content)
        knowledge = Knowledge(tenant_id=tenant_id, title=title, content=content, source_type=source_type, file_path=file_path)
        self.db.add(knowledge)
        self.db.flush()
        for index, chunk in enumerate(chunks):
            self.db.add(
                KnowledgeChunk(
                    knowledge_id=knowledge.id,
                    content=chunk,
                    chunk_index=index,
                    vector_id=f"local-{knowledge.id}-{index}",
                    token_count=max(1, len(chunk) // 4),
                )
            )
        self.db.commit()
        self.db.refresh(knowledge)
        return knowledge

    def _persist_knowledge(
        self,
        content: str,
        metadata: Dict[str, Any],
        chunks: List[str],
    ) -> Optional[Knowledge]:
        if self.db is None:
            return None

        knowledge = Knowledge(
            tenant_id=str(metadata.get("tenant_id") or "default-tenant"),
            title=str(metadata.get("title") or "未命名知识"),
            content=content,
            source_type=str(metadata.get("source_type") or "manual"),
            file_path=metadata.get("file_path"),
            category=metadata.get("category"),
            tags=metadata.get("tags"),
        )
        self.db.add(knowledge)
        self.db.flush()
        for index, chunk in enumerate(chunks):
            self.db.add(
                KnowledgeChunk(
                    knowledge_id=knowledge.id,
                    content=chunk,
                    chunk_index=index,
                    token_count=max(1, len(chunk) // 4),
                )
            )
        self.db.commit()
        self.db.refresh(knowledge)
        return knowledge

    def _chunk_metadata(self, metadata: Dict[str, Any], knowledge: Optional[Knowledge], index: int) -> Dict[str, Any]:
        return {
            **metadata,
            "knowledge_id": knowledge.id if knowledge else metadata.get("knowledge_id", ""),
            "tenant_id": knowledge.tenant_id if knowledge else metadata.get("tenant_id", "default-tenant"),
            "title": knowledge.title if knowledge else metadata.get("title", "未命名知识"),
            "chunk_index": index,
        }

    def _latest_document_id(self) -> str:
        if self.db is None:
            return ""
        latest = self.db.scalar(select(Knowledge).order_by(Knowledge.created_at.desc()).limit(1))
        return latest.id if latest else ""

    def latest_document(self) -> Optional[Knowledge]:
        if self.db is None:
            return None
        return self.db.scalar(select(Knowledge).order_by(Knowledge.created_at.desc()).limit(1))
