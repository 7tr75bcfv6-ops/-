import sys
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

sys.path.append(str(Path(__file__).resolve().parents[1] / "backend"))

from app.config import Settings, get_settings
from app.dependencies import get_qa_agent, get_rag_service
from app.main import app
from app.models.chat import ChatResponse
from app.models.knowledge import KnowledgeSearchResult
from app.services.presentation_asset_service import PresentationAssetService


class FakeQAAgent:
    async def answer(self, payload):
        return ChatResponse(
            answer=f"已回答：{payload.question}",
            references=["测试知识"],
            session_id=payload.session_id,
            mode="hybrid",
            question_type="product",
            confidence=0.86,
            confidence_threshold=0.7,
            strategy="直接回答+功能演示",
            redirect=None,
            suggested_actions=["展示功能页面"],
        )

    def history(self, session_id: str, limit: int):
        return [
            SimpleNamespace(
                id="chat-1",
                session_id=session_id,
                customer_id="customer-1",
                role="user",
                content="系统支持多少用户？",
                created_at=datetime.utcnow(),
            )
        ][:limit]

    def chunk_text(self, text: str, size: int = 40):
        return [text[index : index + size] for index in range(0, len(text), size)]


class FakeRAGService:
    async def search(self, query: str, k: int = 5):
        return [
            KnowledgeSearchResult(
                document_id="doc-1",
                title="测试知识",
                content=f"命中问题：{query}",
                score=0.91,
            )
        ][:k]


@pytest.fixture()
def client():
    app.dependency_overrides[get_qa_agent] = lambda: FakeQAAgent()
    app.dependency_overrides[get_rag_service] = lambda: FakeRAGService()
    app.dependency_overrides[get_settings] = lambda: Settings(
        API_V1_PREFIX="/api/v1",
        RAG_TOP_K=3,
        DASHSCOPE_API_KEY="",
        PINECONE_API_KEY="",
    )
    test_client = TestClient(app)
    yield test_client
    test_client.close()
    app.dependency_overrides.clear()


class TestSystemAPI:
    def test_health_check(self, client):
        response = client.get("/health")

        assert response.status_code == 200
        assert response.json()["status"] == "ok"
        assert response.json()["service"] == "智售通"


class TestChatAPI:
    def test_send_question(self, client):
        response = client.post(
            "/api/v1/chat",
            json={
                "question": "这个系统支持多少用户？",
                "session_id": "api-session-1",
                "customer_id": "api-customer-1",
            },
        )

        body = response.json()
        assert response.status_code == 200
        assert body["session_id"] == "api-session-1"
        assert body["question_type"] == "product"
        assert body["confidence"] == 0.86
        assert "已回答" in body["answer"]

    def test_get_history(self, client):
        response = client.get("/api/v1/chat/history", params={"session_id": "api-session-2", "limit": 10})

        body = response.json()
        assert response.status_code == 200
        assert body["session_id"] == "api-session-2"
        assert body["messages"][0]["content"] == "系统支持多少用户？"

    def test_validation_error_for_empty_question(self, client):
        response = client.post("/api/v1/chat", json={"question": "", "session_id": "api-session-3"})

        assert response.status_code == 422


class TestKnowledgeAPI:
    def test_search_knowledge(self, client):
        response = client.get("/api/v1/knowledge/search", params={"q": "知识库"})

        body = response.json()
        assert response.status_code == 200
        assert body[0]["title"] == "测试知识"
        assert body[0]["score"] == 0.91


class TestVoiceAPI:
    def test_synthesize_without_xunfei_key_uses_browser_fallback(self, client):
        response = client.post(
            "/api/v1/voice/synthesize",
            json={"text": "欢迎了解智售通", "rate": 1.1, "volume": 70},
        )

        body = response.json()
        assert response.status_code == 200
        assert body["mode"] == "offline_text"
        assert body["audio_url"] == ""
        assert body["subtitle"] == "欢迎了解智售通"


class TestPresentationUploadAPI:
    def test_upload_rejects_unsupported_file_type(self, client):
        response = client.post(
            "/api/v1/presentation/upload",
            files={"file": ("demo.txt", b"hello", "text/plain")},
        )

        assert response.status_code == 422
        assert "仅支持上传" in response.json()["detail"]

    def test_upload_returns_slide_assets_when_conversion_succeeds(self, client, tmp_path):
        def fake_render(self, pdf_path, slides_dir):
            slide_path = slides_dir / "slide-1.png"
            slide_path.write_bytes(b"fake-png")
            return [slide_path]

        with patch.object(PresentationAssetService, "_render_pdf_pages", fake_render):
            response = client.post(
                "/api/v1/presentation/upload",
                files={"file": ("demo.pdf", b"%PDF-1.4 fake", "application/pdf")},
            )

        body = response.json()
        assert response.status_code == 200
        assert body["title"] == "demo"
        assert body["status"] == "converted"
        assert body["total_slides"] == 1
        assert body["slides"][0]["image_url"].startswith("/media/presentations/")

        media_response = client.get(body["slides"][0]["image_url"])
        assert media_response.status_code == 200
