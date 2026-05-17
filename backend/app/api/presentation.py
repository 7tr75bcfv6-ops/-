from datetime import datetime

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, WebSocket, WebSocketDisconnect
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.presenter_agent import PresenterAgent
from app.dependencies import get_db, get_presenter_agent
from app.models.customer import Customer
from app.models.presentation import Presentation, PresentationState
from app.models.session import PresentationStartRequest, Session as VisitSession
from app.config import Settings, get_settings
from app.services.presentation_asset_service import PresentationAssetError, PresentationAssetService


router = APIRouter(prefix="/presentation", tags=["Presentation"])
websocket_router = APIRouter(tags=["WebSocket"])


class PresentationSlideAssetResponse(BaseModel):
    id: str
    index: int
    image_url: str
    notes: str
    duration: int
    keywords: list[str]


class PresentationUploadResponse(BaseModel):
    deck_id: str
    title: str
    original_url: str
    pdf_url: str
    slides: list[PresentationSlideAssetResponse]
    total_slides: int
    status: str


@router.post("/start", response_model=PresentationState)
async def start_presentation(
    payload: PresentationStartRequest,
    db: Session = Depends(get_db),
    presenter_agent: PresenterAgent = Depends(get_presenter_agent),
) -> PresentationState:
    result = await presenter_agent.run({"topic": payload.topic})
    visit_session = _ensure_visit_session(db, payload.session_id)
    presentation = db.scalar(select(Presentation).where(Presentation.session_id == visit_session.id))
    if presentation:
        presentation.topic = payload.topic
        presentation.status = "running"
        presentation.current_slide = payload.start_slide
        presentation.script = str(result["script"])
    else:
        presentation = Presentation(
            session_id=visit_session.id,
            customer_id=visit_session.customer_id,
            topic=payload.topic,
            status="running",
            current_slide=payload.start_slide,
            script=str(result["script"]),
        )
        db.add(presentation)
    db.commit()
    db.refresh(presentation)
    return PresentationState.model_validate(presentation)


@router.post("/upload", response_model=PresentationUploadResponse)
async def upload_presentation(
    file: UploadFile = File(...),
    settings: Settings = Depends(get_settings),
) -> PresentationUploadResponse:
    service = PresentationAssetService(settings)
    try:
        deck = await service.upload_and_convert(file)
    except PresentationAssetError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return PresentationUploadResponse(
        deck_id=deck.deck_id,
        title=deck.title,
        original_url=deck.original_url,
        pdf_url=deck.pdf_url,
        slides=[
            PresentationSlideAssetResponse(
                id=slide.id,
                index=slide.index,
                image_url=slide.image_url,
                notes=slide.notes,
                duration=slide.duration,
                keywords=slide.keywords,
            )
            for slide in deck.slides
        ],
        total_slides=deck.total_slides,
        status=deck.status,
    )


def _ensure_visit_session(db: Session, session_id: str) -> VisitSession:
    customer = db.get(Customer, "default-customer")
    if not customer:
        customer = Customer(
            id="default-customer",
            name="默认客户",
            company="演示客户",
            stage="demo",
        )
        db.add(customer)
        db.flush()

    visit_session = db.get(VisitSession, session_id)
    if not visit_session:
        visit_session = VisitSession(
            id=session_id,
            customer_id=customer.id,
            title="宣讲会话",
            status="active",
            visit_type="demo",
        )
        db.add(visit_session)
        db.flush()
    return visit_session


@router.post("/stop", response_model=PresentationState)
async def stop_presentation(
    session_id: str = "default-presentation",
    db: Session = Depends(get_db),
) -> PresentationState:
    visit_session = _ensure_visit_session(db, session_id)
    presentation = db.scalar(select(Presentation).where(Presentation.session_id == visit_session.id))
    if presentation is None:
        presentation = Presentation(
            session_id=visit_session.id,
            customer_id=visit_session.customer_id,
            status="stopped",
            script="",
        )
        db.add(presentation)

    presentation.status = "stopped"
    presentation.stopped_at = datetime.utcnow()
    db.commit()
    db.refresh(presentation)
    return PresentationState.model_validate(presentation)


@websocket_router.websocket("/ws/presentation")
async def presentation_websocket(
    websocket: WebSocket,
    presenter_agent: PresenterAgent = Depends(get_presenter_agent),
) -> None:
    await websocket.accept()
    await websocket.send_json({"type": "connected", "message": "智售通宣讲控制已连接"})
    try:
        while True:
            payload = await websocket.receive_json()
            action = str(payload.get("action") or "status")
            try:
                result = await presenter_agent.run(payload)
            except ValueError as exc:
                await websocket.send_json({"type": "error", "message": str(exc)})
                continue
            await websocket.send_json(
                {
                    "type": "presentation_state",
                    "session_id": payload.get("session_id", "ws-presentation"),
                    "action": action,
                    "state": result.get("controller", {}),
                    "status": result.get("status"),
                    "script": result.get("script", ""),
                }
            )
    except WebSocketDisconnect:
        return
