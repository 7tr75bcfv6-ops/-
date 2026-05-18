from fastapi import APIRouter

from app.api import analytics, auth, avatar, billing, chat, customers, knowledge, plans, presentation, sessions, support, tenants, voice
from app.config import get_settings


settings = get_settings()

api_router = APIRouter(prefix=settings.API_V1_PREFIX)
api_router.include_router(auth.router)
api_router.include_router(tenants.router)
api_router.include_router(plans.router)
api_router.include_router(billing.router)
api_router.include_router(customers.router)
api_router.include_router(sessions.router)
api_router.include_router(chat.router)
api_router.include_router(presentation.router)
api_router.include_router(knowledge.router)
api_router.include_router(analytics.router)
api_router.include_router(support.router)
api_router.include_router(voice.router)
api_router.include_router(avatar.router)

websocket_router = APIRouter()
websocket_router.include_router(chat.websocket_router)
websocket_router.include_router(presentation.websocket_router)
websocket_router.include_router(support.websocket_router)
