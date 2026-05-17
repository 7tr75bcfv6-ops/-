from collections.abc import Generator
from pathlib import Path

from fastapi import Depends
from redis import Redis
from sqlalchemy import create_engine, inspect, select, text
from sqlalchemy.orm import Session, sessionmaker

from app.agents.coordinator import AgentCoordinator
from app.agents.presenter_agent import PresenterAgent
from app.agents.qa_agent import QAAgent
from app.config import Settings, get_settings
from app.models.base import Base
from app.models.chat import Chat
from app.models.customer import Customer
from app.models.knowledge import Knowledge, KnowledgeChunk
from app.models.presentation import Presentation
from app.models.session import AnalyticsReport, Session as VisitSession
from app.services.analytics_service import AnalyticsService
from app.services.llm_service import LLMService
from app.services.rag_service import RAGService
from app.services.voice_service import VoiceService


settings = get_settings()
Path("./data").mkdir(parents=True, exist_ok=True)

engine = create_engine(
    settings.DATABASE_URL,
    connect_args={"check_same_thread": False} if settings.DATABASE_URL.startswith("sqlite") else {},
)
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)


def init_database(seed: bool = True) -> None:
    Base.metadata.create_all(bind=engine)
    _migrate_sqlite_schema()
    if not seed:
        return

    with SessionLocal() as db:
        customer = db.get(Customer, "default-customer")
        if not customer:
            customer = Customer(
                id="default-customer",
                name="默认客户",
                company="演示客户",
                industry="企业信息化",
                stage="demo",
            )
            db.add(customer)

        visit_session = db.get(VisitSession, "default")
        if not visit_session:
            visit_session = VisitSession(
                id="default",
                customer_id=customer.id,
                title="默认售前会话",
                status="active",
                visit_type="demo",
            )
            db.add(visit_session)

        exists = db.scalar(select(Knowledge).limit(1))
        if exists:
            db.commit()
            return

        knowledge = Knowledge(
            title="智售通MVP能力说明",
            source_type="seed",
            content=(
                "智售通支持AI数字人宣讲PPT、实时问答交互、知识库检索、客户洞察分析和会议纪要生成。"
                "离线模式保留PPT播放、本地知识检索、历史问答缓存和基础数字人动作；"
                "在线模式可接入通义千问、讯飞语音和Pinecone向量数据库增强效果。"
            ),
        )
        db.add(knowledge)
        db.flush()
        db.add(
            KnowledgeChunk(
                knowledge_id=knowledge.id,
                content=knowledge.content,
                chunk_index=0,
                metadata_json='{"source":"seed"}',
            )
        )
        db.commit()


def _migrate_sqlite_schema() -> None:
    if not settings.DATABASE_URL.startswith("sqlite"):
        return

    inspector = inspect(engine)
    if "chat_messages" in inspector.get_table_names():
        columns = {column["name"] for column in inspector.get_columns("chat_messages")}
        with engine.begin() as connection:
            if "session_id" not in columns:
                connection.execute(text("ALTER TABLE chat_messages ADD COLUMN session_id VARCHAR(80) DEFAULT 'default'"))
            if "customer_id" not in columns:
                connection.execute(text("ALTER TABLE chat_messages ADD COLUMN customer_id VARCHAR(80)"))


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_redis(settings: Settings = Depends(get_settings)) -> Redis:
    return Redis.from_url(settings.REDIS_URL, decode_responses=True)


def get_llm_service(settings: Settings = Depends(get_settings)) -> LLMService:
    return LLMService(settings)


def get_voice_service(settings: Settings = Depends(get_settings)) -> VoiceService:
    return VoiceService(settings)


def get_rag_service(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> RAGService:
    return RAGService(db=db, settings=settings)


def get_analytics_service(db: Session = Depends(get_db)) -> AnalyticsService:
    return AnalyticsService(db=db)


def get_qa_agent(
    llm_service: LLMService = Depends(get_llm_service),
    rag_service: RAGService = Depends(get_rag_service),
    db: Session = Depends(get_db),
) -> QAAgent:
    return QAAgent(llm_service=llm_service, rag_service=rag_service, db=db)


def get_presenter_agent(
    llm_service: LLMService = Depends(get_llm_service),
    voice_service: VoiceService = Depends(get_voice_service),
) -> PresenterAgent:
    return PresenterAgent(llm_service=llm_service, voice_service=voice_service)


def get_agent_coordinator(
    qa_agent: QAAgent = Depends(get_qa_agent),
    presenter_agent: PresenterAgent = Depends(get_presenter_agent),
    db: Session = Depends(get_db),
) -> AgentCoordinator:
    return AgentCoordinator(qa_agent=qa_agent, presenter_agent=presenter_agent, db=db)
