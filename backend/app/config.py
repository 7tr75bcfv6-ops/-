from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=True,
    )

    # 应用配置
    APP_NAME: str = "智售通"
    APP_VERSION: str = "0.1.0"
    APP_ENV: str = "development"
    DEBUG: bool = True
    LOG_LEVEL: str = "INFO"
    API_V1_PREFIX: str = "/api/v1"
    CORS_ORIGINS: str = (
        "http://localhost:5173,http://127.0.0.1:5173,"
        "http://localhost:5174,http://127.0.0.1:5174,"
        "http://localhost:5181,http://127.0.0.1:5181,"
        "http://localhost:5182,http://127.0.0.1:5182"
    )
    SEED_DEMO_DATA: bool = True
    JWT_SECRET: str = "dev-only-change-me"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=60 * 24 * 7, ge=10)

    # LLM配置：通义千问 / DashScope
    DASHSCOPE_API_KEY: str = ""
    DASHSCOPE_MODEL: str = "qwen-turbo"
    DASHSCOPE_BASE_URL: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    EMBEDDING_MODEL: str = "text-embedding-v3"
    EMBEDDING_DIMENSION: int = 1024
    EXTERNAL_API_TIMEOUT_SECONDS: int = 30

    # 语音配置：讯飞
    XUNFEI_APP_ID: str = ""
    XUNFEI_API_KEY: str = ""
    XUNFEI_API_SECRET: str = ""

    # 向量数据库：Pinecone
    PINECONE_API_KEY: str = ""
    PINECONE_ENVIRONMENT: str = ""
    PINECONE_INDEX: str = "zhishoutong"
    PINECONE_NAMESPACE: str = "default"

    # Redis
    REDIS_URL: str = "redis://localhost:6379"

    # SQLite
    DATABASE_URL: str = "sqlite:///./data/zhishoutong.db"
    UPLOAD_DIR: str = "./data/uploads"
    MEDIA_DIR: str = "./data/media"
    MEDIA_URL_PREFIX: str = "/media"
    DB_BACKUP_DIR: str = "./data/backups"

    # 支付 / WebRTC
    ALIPAY_APP_ID: str = ""
    ALIPAY_GATEWAY_URL: str = "https://openapi-sandbox.dl.alipaydev.com/gateway.do"
    ALIPAY_RETURN_URL: str = ""
    ALIPAY_NOTIFY_URL: str = ""
    WEBRTC_ICE_SERVERS: str = '[{"urls":"stun:stun.l.google.com:19302"}]'

    # RAG / Chat
    MAX_HISTORY_MESSAGES: int = Field(default=50, ge=1, le=500)
    RAG_TOP_K: int = Field(default=5, ge=1, le=20)
    RAG_CHUNK_SIZE: int = Field(default=500, ge=100, le=2000)
    RAG_CHUNK_OVERLAP: int = Field(default=50, ge=0, le=500)

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def upload_path(self) -> Path:
        path = Path(self.UPLOAD_DIR)
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def media_path(self) -> Path:
        path = Path(self.MEDIA_DIR)
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def backup_path(self) -> Path:
        path = Path(self.DB_BACKUP_DIR)
        path.mkdir(parents=True, exist_ok=True)
        return path


@lru_cache
def get_settings() -> Settings:
    return Settings()
