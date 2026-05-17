import sys
from pathlib import Path
from unittest.mock import AsyncMock

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

sys.path.append(str(Path(__file__).resolve().parents[1] / "backend"))

from app.agents.answer_formatter import AnswerFormatter
from app.agents.confidence_evaluator import ConfidenceEvaluator
from app.agents.qa_agent import QAAgent
from app.agents.question_classifier import QuestionClassifier
from app.models.base import Base
from app.models.chat import ChatRequest
from app.models.knowledge import KnowledgeSearchResult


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
def mock_llm():
    llm = type("MockLLM", (), {})()
    llm.generate = AsyncMock(return_value="我们的系统支持最多10000个并发用户，并可按业务规模横向扩展。")
    return llm


@pytest.fixture()
def mock_rag():
    rag = type("MockRAG", (), {})()
    rag.search = AsyncMock(
        return_value=[
            KnowledgeSearchResult(
                document_id="doc-1",
                title="用户规模说明",
                content="智售通系统功能支持10000用户并发访问，适合大型售前团队统一使用。",
                score=0.95,
            )
        ]
    )
    return rag


@pytest.fixture()
def qa_agent(db_session, mock_llm, mock_rag):
    return QAAgent(llm_service=mock_llm, rag_service=mock_rag, db=db_session)


class TestQuestionClassifier:
    def test_classify_product_question(self):
        classification = QuestionClassifier().classify("这个系统有哪些功能，可以做演示吗？")

        assert classification.question_type == "product"
        assert classification.confidence_threshold == 0.7
        assert "直接回答" in classification.strategy

    def test_classify_price_question(self):
        classification = QuestionClassifier().classify("智售通一年报价多少钱？")

        assert classification.question_type == "price"
        assert classification.redirect is not None
        assert classification.confidence_threshold == 0.5

    def test_classify_technical_question(self):
        classification = QuestionClassifier().classify("系统如何私有化部署，接口怎么集成？")

        assert classification.question_type == "technical"
        assert "架构图" in classification.strategy

    def test_classify_unknown_question(self):
        classification = QuestionClassifier().classify("明天天气怎么样？")

        assert classification.question_type == "unknown"
        assert classification.template == "这个问题我需要确认一下，稍后给您详细解答"


class TestConfidenceEvaluator:
    def test_high_confidence_with_relevant_evidence(self):
        classifier = QuestionClassifier()
        classification = classifier.classify("系统功能支持多少用户？")
        references = [
            KnowledgeSearchResult(
                document_id="doc-1",
                title="用户规模说明",
                content="智售通系统功能支持10000用户并发访问，支持大型团队使用。",
                score=0.95,
            )
        ]

        result = ConfidenceEvaluator().evaluate(
            question="系统功能支持多少用户？",
            classification=classification,
            retrieval_results=references,
            history_size=2,
        )

        assert result.score >= classification.confidence_threshold
        assert result.is_confident is True
        assert result.retrieval_score == 0.95

    def test_unknown_question_should_redirect_when_no_evidence(self):
        classification = QuestionClassifier().classify("你能预测下个月汇率吗？")

        result = ConfidenceEvaluator().evaluate(
            question="你能预测下个月汇率吗？",
            classification=classification,
            retrieval_results=[],
        )

        assert result.is_confident is False
        assert result.score < classification.confidence_threshold


class TestAnswerFormatter:
    def test_price_answer_contains_redirect(self):
        classification = QuestionClassifier().classify("价格是多少？")
        confidence = ConfidenceEvaluator().evaluate("价格是多少？", classification, [])

        formatted = AnswerFormatter().format(
            raw_answer="费用会受部署方式、知识库规模和调用量影响。",
            classification=classification,
            confidence=confidence,
            references=[],
        )

        assert formatted.redirect is not None
        assert "销售经理" in formatted.answer
        assert "转交销售经理" in formatted.suggested_actions


class TestQAAgent:
    @pytest.mark.asyncio
    async def test_answer_with_high_confidence(self, qa_agent, mock_rag, mock_llm):
        response = await qa_agent.answer(
            ChatRequest(
                question="系统功能支持多少用户？",
                session_id="session-agent-1",
                customer_id="customer-agent-1",
            )
        )

        assert response.confidence is not None
        assert response.confidence > 0.7
        assert response.redirect is None
        assert "10000" in response.answer
        assert response.references == ["用户规模说明"]
        mock_rag.search.assert_awaited_once()
        mock_llm.generate.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_unknown_question_uses_graceful_handoff(self, qa_agent, mock_llm):
        response = await qa_agent.answer(
            ChatRequest(
                question="你们公司楼下有没有停车场？",
                session_id="session-agent-2",
                customer_id="customer-agent-2",
            )
        )

        assert response.question_type == "unknown"
        assert response.redirect == "这个问题我需要确认一下，稍后给您详细解答"
        assert "待跟进" in response.answer or "人工" in response.answer
        mock_llm.generate.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_stream_answer_yields_references_delta_and_done(self, qa_agent):
        chunks = [
            item
            async for item in qa_agent.stream_answer(
                ChatRequest(
                    question="系统功能支持多少用户？",
                    session_id="session-agent-3",
                    customer_id="customer-agent-3",
                ),
                chunk_size=10,
            )
        ]

        assert chunks[0]["type"] == "references"
        assert any(chunk["type"] == "delta" for chunk in chunks)
        assert chunks[-1]["type"] == "done"
