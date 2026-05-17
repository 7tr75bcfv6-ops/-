from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Optional

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


API_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(API_ROOT.parent.parent / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    app_name: str = "智售通"
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    web_origin: str = "http://localhost:5173"

    sqlite_path: str = "../../data/sqlite/zhishoutong.db"
    upload_dir: str = "../../data/uploads"
    cache_dir: str = "../../data/cache"
    redis_url: str = "redis://localhost:6379/0"

    offline_mode: bool = False
    daily_budget_cny: int = 30

    qwen_api_key: Optional[str] = None
    qwen_base_url: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    qwen_model: str = "qwen-plus"

    pinecone_api_key: Optional[str] = None
    pinecone_index: str = "zhishoutong-kb"
    pinecone_namespace: str = "mvp"

    xfyun_app_id: Optional[str] = None
    xfyun_api_key: Optional[str] = None
    xfyun_api_secret: Optional[str] = None

    max_rag_hits: int = Field(default=5, ge=1, le=20)

    def resolve_path(self, raw_path: str) -> Path:
        path = Path(raw_path)
        if path.is_absolute():
            return path
        return (API_ROOT / path).resolve()

    @property
    def sqlite_file(self) -> Path:
        return self.resolve_path(self.sqlite_path)

    @property
    def uploads_path(self) -> Path:
        return self.resolve_path(self.upload_dir)

    @property
    def cache_path(self) -> Path:
        return self.resolve_path(self.cache_dir)


@lru_cache
def get_settings() -> Settings:
    return Settings()
