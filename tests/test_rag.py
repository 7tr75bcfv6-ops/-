import sys
from pathlib import Path

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

sys.path.append(str(Path(__file__).resolve().parents[1] / "backend"))

from app.config import Settings
from app.models.base import Base
from app.models.knowledge import Knowledge, KnowledgeChunk
from app.services.document_processor import DocumentProcessor
from app.services.rag_service import RAGService


@pytest.fixture()
def db_session():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    TestingSession = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    session = TestingSession()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(engine)


@pytest.fixture()
def rag_settings(tmp_path):
    return Settings(
        SEED_DEMO_DATA=False,
        UPLOAD_DIR=str(tmp_path / "uploads"),
        RAG_CHUNK_SIZE=120,
        RAG_CHUNK_OVERLAP=10,
        DASHSCOPE_API_KEY="",
        PINECONE_API_KEY="",
    )


@pytest.fixture()
def rag_service(db_session, rag_settings):
    return RAGService(db=db_session, settings=rag_settings)


class TestDocumentProcessor:
    def test_split_text_uses_overlap_and_keeps_content(self):
        processor = DocumentProcessor(chunk_size=60, chunk_overlap=10)
        text = "智售通支持AI数字人宣讲、知识库问答、客户洞察和会议纪要生成。" * 4

        chunks = processor.split_text(text)

        assert len(chunks) > 1
        assert all(chunk.strip() for chunk in chunks)
        assert any("知识库" in chunk for chunk in chunks)

    def test_extract_text_from_txt_bytes(self, tmp_path):
        path = tmp_path / "demo.txt"
        content = "智售通知识库测试文本"
        path.write_text(content, encoding="utf-8")

        assert DocumentProcessor().extract_text(path) == content


class TestRAGService:
    @pytest.mark.asyncio
    async def test_add_document_persists_knowledge_and_chunks(self, rag_service, db_session):
        vector_ids = await rag_service.add_document(
            "智售通支持实时问答、PPT宣讲和会议纪要自动生成。",
            metadata={"title": "能力说明", "source_type": "manual"},
        )

        knowledge = db_session.scalar(select(Knowledge).where(Knowledge.title == "能力说明"))
        chunks = db_session.scalars(select(KnowledgeChunk).where(KnowledgeChunk.knowledge_id == knowledge.id)).all()

        assert knowledge is not None
        assert len(vector_ids) == len(chunks)
        assert chunks[0].vector_id == vector_ids[0]

    @pytest.mark.asyncio
    async def test_search_falls_back_to_sqlite_keyword_search(self, rag_service):
        await rag_service.add_document(
            "智售通离线模式支持本地知识检索、历史问答缓存和基础数字人动作。",
            metadata={"title": "离线能力", "source_type": "manual"},
        )

        results = await rag_service.search("离线模式支持什么？", k=3)

        assert results
        assert results[0].title == "离线能力"
        assert "离线模式" in results[0].content
        assert results[0].score >= 0.5

    @pytest.mark.asyncio
    async def test_build_context_respects_token_budget(self, rag_service):
        await rag_service.add_document(
            "智售通知识库可以把产品文档切分后用于问答检索。" * 20,
            metadata={"title": "知识库说明", "source_type": "manual"},
        )

        context = await rag_service.build_context("知识库问答", max_tokens=30)

        assert "知识库" in context
        assert len(context) < 400

    def test_create_document_sync_entrypoint(self, rag_service, db_session):
        document = rag_service.create_document(
            title="同步创建",
            content="同步入口用于兼容现有知识库API。",
            source_type="manual",
        )

        db_session.refresh(document)
        assert document.id
        assert document.title == "同步创建"
        assert document.chunks
