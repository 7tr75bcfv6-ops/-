from collections.abc import Generator
from datetime import datetime, timedelta
import re
import shutil
from pathlib import Path
from typing import Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from redis import Redis
from sqlalchemy import create_engine, inspect, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from app.agents.coordinator import AgentCoordinator
from app.agents.presenter_agent import PresenterAgent
from app.agents.qa_agent import QAAgent
from app.config import Settings, get_settings
from app.core.security import create_access_token, decode_access_token, hash_password
from app.models.account import Tenant, User
from app.models.base import Base
from app.models.billing import Subscription, SubscriptionPlan
from app.models.chat import Chat
from app.models.customer import Customer
from app.models.knowledge import Knowledge, KnowledgeChunk
from app.models.narration import AvatarRenderJob, NarrationPlan, PlaybackEvent, PlaybackSessionState, PresentationDeck
from app.models.presentation import Presentation, SlideScript
from app.models.support import SupportRoom
from app.models.session import AnalyticsReport, Session as VisitSession
from app.services.analytics_service import AnalyticsService
from app.services.llm_service import LLMService
from app.services.rag_service import RAGService
from app.services.voice_service import VoiceService


settings = get_settings()
Path("./data").mkdir(parents=True, exist_ok=True)
bearer_scheme = HTTPBearer(auto_error=False)

engine = create_engine(
    settings.DATABASE_URL,
    connect_args={"check_same_thread": False} if settings.DATABASE_URL.startswith("sqlite") else {},
)
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)


def init_database(seed: bool = True) -> None:
    _backup_sqlite_database()
    Base.metadata.create_all(bind=engine)
    _migrate_sqlite_schema()
    if not seed:
        return

    with SessionLocal() as db:
        plan = db.scalar(select(SubscriptionPlan).where(SubscriptionPlan.code == "professional"))
        if not plan:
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
            db.add(plan)

        tenant = db.get(Tenant, "default-tenant")
        if not tenant:
            tenant = Tenant(
                id="default-tenant",
                name="演示团队",
                slug="demo-team",
                status="trial",
                trial_ends_at=datetime.utcnow() + timedelta(days=7),
            )
            db.add(tenant)

        owner = db.get(User, "default-owner")
        if not owner:
            owner = User(
                id="default-owner",
                tenant_id=tenant.id,
                name="演示管理员",
                email="demo@zhishoutong.local",
                role="owner",
                password_hash=hash_password("demo123456"),
            )
            db.add(owner)

        subscription = db.scalar(select(Subscription).where(Subscription.tenant_id == tenant.id))
        if not subscription:
            subscription = Subscription(
                tenant_id=tenant.id,
                plan_id=plan.id,
                status="trial",
                billing_cycle="yearly",
                trial_ends_at=tenant.trial_ends_at,
            )
            db.add(subscription)

        customer = db.get(Customer, "default-customer")
        if not customer:
            customer = Customer(
                id="default-customer",
                tenant_id=tenant.id,
                owner_id=owner.id,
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
                tenant_id=tenant.id,
                owner_id=owner.id,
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
            tenant_id=tenant.id,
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
    table_names = set(inspector.get_table_names())
    with engine.begin() as connection:
        if "chat_messages" in table_names:
            columns = {column["name"] for column in inspector.get_columns("chat_messages")}
            if "session_id" not in columns:
                connection.execute(text("ALTER TABLE chat_messages ADD COLUMN session_id VARCHAR(80) DEFAULT 'default'"))
            if "customer_id" not in columns:
                connection.execute(text("ALTER TABLE chat_messages ADD COLUMN customer_id VARCHAR(80)"))

        for table in ("customers", "sessions", "chats", "presentations", "analytics_reports", "knowledge"):
            if table in table_names:
                _add_column_if_missing(connection, inspector, table, "tenant_id", "VARCHAR(36) DEFAULT 'default-tenant' NOT NULL")

        for table in ("customers", "sessions"):
            if table in table_names:
                _add_column_if_missing(connection, inspector, table, "owner_id", "VARCHAR(36)")

        if "customers" in table_names:
            _add_column_if_missing(connection, inspector, "customers", "demand_summary", "TEXT")

        if "presentations" in table_names:
            _add_column_if_missing(connection, inspector, "presentations", "deck_id", "VARCHAR(80)")
            _add_column_if_missing(connection, inspector, "presentations", "title", "VARCHAR(160)")


def _add_column_if_missing(connection, inspector, table: str, column: str, ddl: str) -> None:
    columns = {item["name"] for item in inspector.get_columns(table)}
    if column not in columns:
        connection.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}"))


def _backup_sqlite_database() -> None:
    if not settings.DATABASE_URL.startswith("sqlite"):
        return
    try:
        database_url = make_url(settings.DATABASE_URL)
        raw_path = database_url.database
    except Exception:
        raw_path = settings.DATABASE_URL.replace("sqlite:///", "", 1)
    if not raw_path:
        return
    db_path = Path(raw_path)
    if not db_path.is_absolute():
        db_path = Path.cwd() / db_path
    if not db_path.exists():
        return
    stamp = datetime.utcnow().strftime("%Y%m%d%H%M%S")
    target = settings.backup_path / f"{db_path.stem}-{stamp}{db_path.suffix or '.db'}"
    shutil.copy2(db_path, target)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def normalize_email(email: str) -> str:
    return email.strip().lower()


def slugify_tenant(name: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return base or "team"


def issue_token(user: User, settings: Settings = settings) -> str:
    return create_access_token(
        {"sub": user.id, "tenant_id": user.tenant_id, "role": user.role},
        secret=settings.JWT_SECRET,
        expires_minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES,
    )


def get_optional_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> Optional[User]:
    if credentials is None:
        return None
    try:
        payload = decode_access_token(credentials.credentials, settings.JWT_SECRET)
    except ValueError:
        return None
    user_id = str(payload.get("sub") or "")
    user = db.get(User, user_id)
    if not user or user.status != "active":
        return None
    return user


def get_current_user(user: Optional[User] = Depends(get_optional_user)) -> User:
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="请先登录智售通。",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


def get_current_tenant(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Tenant:
    tenant = db.get(Tenant, user.tenant_id)
    if tenant is None:
        raise HTTPException(status_code=403, detail="当前账号没有可用团队。")
    return tenant


def require_admin(user: User = Depends(get_current_user)) -> User:
    if user.role not in {"owner", "admin"}:
        raise HTTPException(status_code=403, detail="需要管理员权限。")
    return user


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
