from fastapi import APIRouter

from app.api.v1 import chat, insights, knowledge, meeting, presentation, session, speech


api_router = APIRouter()
api_router.include_router(chat.router)
api_router.include_router(knowledge.router)
api_router.include_router(meeting.router)
api_router.include_router(insights.router)
api_router.include_router(presentation.router)
api_router.include_router(speech.router)
api_router.include_router(session.router)

