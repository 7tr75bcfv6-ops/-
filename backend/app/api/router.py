from fastapi import APIRouter

from app.api import analytics, chat, knowledge, presentation, voice
from app.config import get_settings


settings = get_settings()

api_router = APIRouter(prefix=settings.API_V1_PREFIX)
api_router.include_router(chat.router)
api_router.include_router(presentation.router)
api_router.include_router(knowledge.router)
api_router.include_router(analytics.router)
api_router.include_router(voice.router)

websocket_router = APIRouter()
websocket_router.include_router(chat.websocket_router)
websocket_router.include_router(presentation.websocket_router)
