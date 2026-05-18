import sys
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

sys.path.append(str(Path(__file__).resolve().parents[1] / "backend"))

from app.config import Settings, get_settings
from app.core.security import hash_password
from app.dependencies import get_db, get_qa_agent, get_rag_service
from app.main import app
from app.models.account import Tenant, User
from app.models.base import Base
from app.models.billing import Subscription, SubscriptionPlan
from app.models.chat import ChatResponse
from app.models.customer import Customer
from app.models.knowledge import KnowledgeSearchResult
from app.models.session import Session as VisitSession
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
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestSessionLocal = sessionmaker(bind=test_engine, autocommit=False, autoflush=False)
    Base.metadata.create_all(bind=test_engine)
    _seed_test_database(TestSessionLocal)

    def override_get_db():
        db = TestSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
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
    Base.metadata.drop_all(bind=test_engine)


def _seed_test_database(TestSessionLocal) -> None:
    with TestSessionLocal() as db:
        trial_ends_at = datetime.utcnow() + timedelta(days=7)
        plan = SubscriptionPlan(
            id="plan-professional",
            name="专业版",
            code="professional",
            monthly_price_cents=9800,
            yearly_price_cents=98000,
            max_users=20,
            max_customers=2000,
            features_json='["客户池","AI宣讲","知识库问答","客户洞察","音视频远程支援"]',
        )
        tenant = Tenant(
            id="default-tenant",
            name="演示团队",
            slug="demo-team",
            status="trial",
            trial_ends_at=trial_ends_at,
        )
        owner = User(
            id="default-owner",
            tenant_id=tenant.id,
            name="演示管理员",
            email="demo@zhishoutong.local",
            role="owner",
            password_hash=hash_password("demo123456"),
        )
        subscription = Subscription(
            tenant_id=tenant.id,
            plan_id=plan.id,
            status="trial",
            billing_cycle="yearly",
            trial_ends_at=trial_ends_at,
        )
        customer = Customer(
            id="default-customer",
            tenant_id=tenant.id,
            owner_id=owner.id,
            name="默认客户",
            company="演示客户",
            industry="企业信息化",
            stage="demo",
            demand_summary="希望了解AI数字人宣讲、知识库问答和会后纪要能力。",
        )
        visit_session = VisitSession(
            id="default",
            tenant_id=tenant.id,
            owner_id=owner.id,
            customer_id=customer.id,
            title="默认售前会话",
            status="active",
            visit_type="demo",
        )
        db.add_all([plan, tenant, owner, subscription, customer, visit_session])
        db.commit()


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
    def test_list_voice_styles(self, client):
        response = client.get("/api/v1/voice/styles")

        body = response.json()
        assert response.status_code == 200
        assert {item["id"] for item in body} >= {
            "professional_consultant",
            "tech_presenter",
            "warm_service",
            "senior_expert",
        }

    def test_synthesize_without_xunfei_key_uses_browser_fallback(self, client):
        response = client.post(
            "/api/v1/voice/synthesize",
            json={"text": "欢迎了解智售通", "rate": 1.1, "volume": 70, "style_id": "senior_expert"},
        )

        body = response.json()
        assert response.status_code == 200
        assert body["mode"] == "offline_text"
        assert body["audio_url"] == ""
        assert body["subtitle"] == "欢迎了解智售通"
        assert body["style_id"] == "senior_expert"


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

    def test_commercial_narration_loop(self, client):
        login = client.post(
            "/api/v1/auth/login",
            json={"email": "demo@zhishoutong.local", "password": "demo123456"},
        )
        assert login.status_code == 200
        token = login.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        def fake_render(self, pdf_path, slides_dir):
            slide_path = slides_dir / "slide-1.png"
            slide_path.write_bytes(b"fake-png")
            return [slide_path]

        with patch.object(PresentationAssetService, "_render_pdf_pages", fake_render):
            deck_response = client.post(
                "/api/v1/presentation/decks",
                headers=headers,
                data={"session_id": "default", "customer_id": "default-customer"},
                files={"file": ("commercial.pdf", b"%PDF-1.4 fake", "application/pdf")},
            )

        assert deck_response.status_code == 200
        deck = deck_response.json()
        assert deck["total_slides"] == 1

        plan_response = client.post(
            f"/api/v1/presentation/decks/{deck['id']}/narration/generate",
            headers=headers,
            json={
                "session_id": "default",
                "customer_id": "default-customer",
                "voice_style_id": "professional_consultant",
            },
        )
        assert plan_response.status_code == 200
        plan = plan_response.json()
        assert plan["status"] == "reviewed"
        assert plan["plan"]["segments"][0]["script"]

        approval_response = client.post(
            f"/api/v1/presentation/narration/{plan['id']}/approve",
            headers=headers,
            json={"voice_style_id": "tech_presenter"},
        )
        assert approval_response.status_code == 200
        approved = approval_response.json()
        assert approved["plan"]["status"] == "ready"
        assert approved["render_job"]["status"] == "ready"
        assert approved["render_job"]["assets"][0]["tts_mode"] == "offline_text"
        assert approved["render_job"]["assets"][0]["voice_style_id"] == "tech_presenter"

        deck_list = client.get(
            "/api/v1/presentation/decks",
            headers=headers,
            params={"session_id": "default", "customer_id": "default-customer"},
        )
        assert deck_list.status_code == 200
        assert deck_list.json()[0]["id"] == deck["id"]

        plan_list = client.get(
            "/api/v1/presentation/narration",
            headers=headers,
            params={"session_id": "default", "deck_id": deck["id"]},
        )
        assert plan_list.status_code == 200
        assert plan_list.json()[0]["id"] == plan["id"]

        job_response = client.get(f"/api/v1/avatar/render-jobs/{plan['id']}", headers=headers)
        assert job_response.status_code == 200
        assert job_response.json()["assets"][0]["subtitle"]

        start = client.post(
            "/api/v1/presentation/playback/default/start",
            headers=headers,
            json={"plan_id": plan["id"]},
        )
        assert start.status_code == 200
        assert start.json()["status"] == "presenting"

        interrupt = client.post(
            "/api/v1/presentation/playback/default/interrupt",
            headers=headers,
            json={"plan_id": plan["id"], "question": "实施周期多久？"},
        )
        assert interrupt.status_code == 200
        assert interrupt.json()["status"] == "interrupted"

        resume = client.post(
            "/api/v1/presentation/playback/default/resume",
            headers=headers,
            json={"plan_id": plan["id"]},
        )
        assert resume.status_code == 200
        assert resume.json()["status"] == "presenting"
