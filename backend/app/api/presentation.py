from __future__ import annotations

import json
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, WebSocket, WebSocketDisconnect
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.avatar import create_mock_avatar_job, serialize_render_job
from app.agents.presenter_agent import PresenterAgent
from app.dependencies import get_current_user, get_db, get_llm_service, get_optional_user, get_presenter_agent, get_voice_service
from app.models.account import User
from app.models.customer import Customer
from app.models.narration import (
    NarrationApprovalResponse,
    NarrationApproveRequest,
    NarrationGenerateRequest,
    NarrationPlan,
    NarrationPlanRead,
    NarrationPlanUpdate,
    PlaybackActionRequest,
    PlaybackEvent,
    PlaybackSessionState,
    PlaybackStateRead,
    PresentationDeck,
    PresentationDeckRead,
)
from app.models.presentation import Presentation, PresentationState, SlideScript, SlideScriptRead, SlideScriptUpsert
from app.models.session import PresentationStartRequest, Session as VisitSession
from app.config import Settings, get_settings
from app.services.llm_service import LLMService
from app.services.narration_service import NarrationService
from app.services.presentation_asset_service import PresentationAssetError, PresentationAssetService
from app.services.voice_service import VoiceService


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
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
    presenter_agent: PresenterAgent = Depends(get_presenter_agent),
) -> PresentationState:
    result = await presenter_agent.run({"topic": payload.topic})
    visit_session = _ensure_visit_session(db, payload.session_id, user)
    presentation = db.scalar(select(Presentation).where(Presentation.session_id == visit_session.id))
    if presentation:
        presentation.tenant_id = visit_session.tenant_id
        presentation.topic = payload.topic
        presentation.status = "running"
        presentation.current_slide = payload.start_slide
        presentation.script = str(result["script"])
    else:
        presentation = Presentation(
            tenant_id=visit_session.tenant_id,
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


@router.post("/decks", response_model=PresentationDeckRead)
async def create_deck(
    file: UploadFile = File(...),
    session_id: str = Form(...),
    customer_id: str = Form(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> PresentationDeckRead:
    customer = db.get(Customer, customer_id)
    if customer is None or customer.tenant_id != user.tenant_id:
        raise HTTPException(status_code=404, detail="客户不存在。")
    visit_session = db.get(VisitSession, session_id)
    if visit_session is None or visit_session.tenant_id != user.tenant_id:
        raise HTTPException(status_code=404, detail="拜访会话不存在。")

    service = PresentationAssetService(settings)
    try:
        asset = await service.upload_and_convert(file)
    except PresentationAssetError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    slides = [
        {
            "id": slide.id,
            "index": slide.index,
            "image_url": slide.image_url,
            "notes": slide.notes,
            "duration": slide.duration,
            "keywords": slide.keywords,
        }
        for slide in asset.slides
    ]
    deck = PresentationDeck(
        id=asset.deck_id,
        tenant_id=user.tenant_id,
        session_id=visit_session.id,
        customer_id=customer.id,
        owner_id=user.id,
        title=asset.title,
        original_url=asset.original_url,
        pdf_url=asset.pdf_url,
        total_slides=asset.total_slides,
        status=asset.status,
        slides_json=json.dumps(slides, ensure_ascii=False),
    )
    db.add(deck)
    presentation = db.scalar(select(Presentation).where(Presentation.session_id == visit_session.id))
    if presentation is None:
        presentation = Presentation(
            tenant_id=user.tenant_id,
            session_id=visit_session.id,
            customer_id=customer.id,
            deck_id=deck.id,
            title=deck.title,
            topic=deck.title,
            status="uploaded",
            total_slides=deck.total_slides,
            script="",
        )
        db.add(presentation)
    else:
        presentation.deck_id = deck.id
        presentation.title = deck.title
        presentation.topic = deck.title
        presentation.status = "uploaded"
        presentation.total_slides = deck.total_slides
    db.commit()
    db.refresh(deck)
    return serialize_deck(deck)


@router.get("/decks", response_model=list[PresentationDeckRead])
async def list_decks(
    session_id: Optional[str] = None,
    customer_id: Optional[str] = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[PresentationDeckRead]:
    stmt = select(PresentationDeck).where(PresentationDeck.tenant_id == user.tenant_id)
    if session_id:
        stmt = stmt.where(PresentationDeck.session_id == session_id)
    if customer_id:
        stmt = stmt.where(PresentationDeck.customer_id == customer_id)
    decks = db.scalars(stmt.order_by(PresentationDeck.updated_at.desc())).all()
    return [serialize_deck(deck) for deck in decks]


@router.post("/decks/{deck_id}/narration/generate", response_model=NarrationPlanRead)
async def generate_narration_plan(
    deck_id: str,
    payload: NarrationGenerateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    llm_service: LLMService = Depends(get_llm_service),
) -> NarrationPlanRead:
    deck = db.get(PresentationDeck, deck_id)
    if deck is None or deck.tenant_id != user.tenant_id:
        raise HTTPException(status_code=404, detail="PPT素材不存在。")
    customer = db.get(Customer, payload.customer_id or deck.customer_id)
    plan_document = await NarrationService(llm_service).generate_plan(
        deck=deck,
        customer=customer,
        voice_style_id=payload.voice_style_id,
    )
    plan = NarrationPlan(
        tenant_id=user.tenant_id,
        session_id=payload.session_id or deck.session_id,
        customer_id=payload.customer_id or deck.customer_id,
        deck_id=deck.id,
        title=f"{deck.title} 智能宣讲方案",
        status="reviewed",
        voice_style_id=payload.voice_style_id,
        current_segment_index=0,
        plan_json=plan_document.model_dump_json(),
    )
    db.add(plan)
    db.commit()
    db.refresh(plan)
    _record_playback_event(db, user.tenant_id, plan.session_id, plan.id, "narration_generated", 1, 0, {"deck_id": deck.id})
    return serialize_narration_plan(plan)


@router.get("/narration", response_model=list[NarrationPlanRead])
async def list_narration_plans(
    session_id: Optional[str] = None,
    customer_id: Optional[str] = None,
    deck_id: Optional[str] = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[NarrationPlanRead]:
    stmt = select(NarrationPlan).where(NarrationPlan.tenant_id == user.tenant_id)
    if session_id:
        stmt = stmt.where(NarrationPlan.session_id == session_id)
    if customer_id:
        stmt = stmt.where(NarrationPlan.customer_id == customer_id)
    if deck_id:
        stmt = stmt.where(NarrationPlan.deck_id == deck_id)
    plans = db.scalars(stmt.order_by(NarrationPlan.updated_at.desc())).all()
    return [serialize_narration_plan(plan) for plan in plans]


@router.get("/narration/{plan_id}", response_model=NarrationPlanRead)
async def get_narration_plan(
    plan_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NarrationPlanRead:
    plan = _get_plan(db, plan_id, user)
    return serialize_narration_plan(plan)


@router.patch("/narration/{plan_id}", response_model=NarrationPlanRead)
async def update_narration_plan(
    plan_id: str,
    payload: NarrationPlanUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NarrationPlanRead:
    plan = _get_plan(db, plan_id, user)
    if payload.title is not None:
        plan.title = payload.title
    if payload.voice_style_id is not None:
        plan.voice_style_id = payload.voice_style_id
    if payload.plan is not None:
        plan.plan_json = json.dumps(payload.plan, ensure_ascii=False)
    if plan.status in {"approved", "rendering", "ready", "presenting", "interrupted"}:
        plan.status = "reviewed"
        plan.approved_at = None
    db.commit()
    db.refresh(plan)
    _record_playback_event(db, user.tenant_id, plan.session_id, plan.id, "narration_updated", 1, plan.current_segment_index, {})
    return serialize_narration_plan(plan)


@router.post("/narration/{plan_id}/approve", response_model=NarrationApprovalResponse)
async def approve_narration_plan(
    plan_id: str,
    payload: NarrationApproveRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    voice_service: VoiceService = Depends(get_voice_service),
) -> NarrationApprovalResponse:
    plan = _get_plan(db, plan_id, user)
    if payload.voice_style_id:
        plan.voice_style_id = payload.voice_style_id
    plan.status = "rendering"
    plan.approved_at = datetime.utcnow()
    db.commit()
    db.refresh(plan)
    job = await create_mock_avatar_job(db, plan, plan.voice_style_id, voice_service)
    plan.status = "ready"
    db.commit()
    db.refresh(plan)
    _upsert_playback_state(db, plan, "ready", "narration_approved")
    _record_playback_event(db, user.tenant_id, plan.session_id, plan.id, "narration_approved", 1, 0, {"render_job_id": job.id})
    return NarrationApprovalResponse(plan=serialize_narration_plan(plan), render_job=serialize_render_job(job))


@router.get("/playback/{session_id}", response_model=PlaybackStateRead)
async def get_playback_state(
    session_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PlaybackStateRead:
    state = db.scalar(
        select(PlaybackSessionState).where(
            PlaybackSessionState.tenant_id == user.tenant_id,
            PlaybackSessionState.session_id == session_id,
        )
    )
    if state is None:
        raise HTTPException(status_code=404, detail="播放状态不存在。")
    return PlaybackStateRead.model_validate(state)


@router.post("/playback/{session_id}/{action}", response_model=PlaybackStateRead)
async def control_playback(
    session_id: str,
    action: str,
    payload: PlaybackActionRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PlaybackStateRead:
    allowed = {"start", "pause", "resume", "stop", "interrupt", "next", "previous", "jump"}
    if action not in allowed:
        raise HTTPException(status_code=422, detail="不支持的播放动作。")
    plan = _resolve_plan_for_playback(db, user, session_id, payload.plan_id)
    state = _upsert_playback_state(db, plan, plan.status if plan.status != "ready" else "ready", f"playback_{action}")

    plan_document = _loads(plan.plan_json, {})
    segments = plan_document.get("segments") if isinstance(plan_document.get("segments"), list) else []
    max_index = max(0, len(segments) - 1)

    if action == "start":
        state.status = "presenting"
        state.started_at = state.started_at or datetime.utcnow()
        state.paused_at = None
        state.completed_at = None
        state.interrupted_question = None
        plan.status = "presenting"
    elif action == "pause":
        state.status = "paused"
        state.paused_at = datetime.utcnow()
    elif action == "resume":
        state.status = "presenting"
        state.paused_at = None
        state.interrupted_question = None
        plan.status = "presenting"
    elif action == "stop":
        state.status = "completed"
        state.completed_at = datetime.utcnow()
        plan.status = "completed"
    elif action == "interrupt":
        state.status = "interrupted"
        state.paused_at = datetime.utcnow()
        state.interrupted_question = payload.question
        plan.status = "interrupted"
    elif action == "next":
        state.segment_index = min(max_index, state.segment_index + 1)
    elif action == "previous":
        state.segment_index = max(0, state.segment_index - 1)
    elif action == "jump":
        state.segment_index = min(max(0, payload.segment_index if payload.segment_index is not None else state.segment_index), max_index)

    if payload.slide_index is not None:
        state.slide_index = payload.slide_index
    elif segments:
        state.slide_index = int(segments[state.segment_index].get("slide_index") or state.segment_index + 1)
    state.last_event = f"playback_{action}"
    db.commit()
    db.refresh(state)
    db.refresh(plan)
    _record_playback_event(
        db,
        user.tenant_id,
        session_id,
        plan.id,
        f"playback_{action}",
        state.slide_index,
        state.segment_index,
        {"question": payload.question, **payload.payload},
    )
    return PlaybackStateRead.model_validate(state)


def _ensure_visit_session(db: Session, session_id: str, user: Optional[User] = None) -> VisitSession:
    tenant_id = user.tenant_id if user else "default-tenant"
    customer = db.get(Customer, "default-customer")
    if not customer:
        customer = Customer(
            id="default-customer",
            tenant_id=tenant_id,
            owner_id=user.id if user else None,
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
            tenant_id=tenant_id,
            owner_id=user.id if user else None,
            customer_id=customer.id,
            title="宣讲会话",
            status="active",
            visit_type="demo",
        )
        db.add(visit_session)
        db.flush()
    return visit_session


def serialize_deck(deck: PresentationDeck) -> PresentationDeckRead:
    return PresentationDeckRead(
        id=deck.id,
        tenant_id=deck.tenant_id,
        session_id=deck.session_id,
        customer_id=deck.customer_id,
        title=deck.title,
        original_url=deck.original_url,
        pdf_url=deck.pdf_url,
        total_slides=deck.total_slides,
        status=deck.status,
        slides=_loads(deck.slides_json, []),
    )


def serialize_narration_plan(plan: NarrationPlan) -> NarrationPlanRead:
    return NarrationPlanRead(
        id=plan.id,
        tenant_id=plan.tenant_id,
        session_id=plan.session_id,
        customer_id=plan.customer_id,
        deck_id=plan.deck_id,
        title=plan.title,
        status=plan.status,
        voice_style_id=plan.voice_style_id,
        current_segment_index=plan.current_segment_index,
        plan=_loads(plan.plan_json, {}),
        approved_at=plan.approved_at,
    )


def _get_plan(db: Session, plan_id: str, user: User) -> NarrationPlan:
    plan = db.get(NarrationPlan, plan_id)
    if plan is None or plan.tenant_id != user.tenant_id:
        raise HTTPException(status_code=404, detail="宣讲方案不存在。")
    return plan


def _resolve_plan_for_playback(db: Session, user: User, session_id: str, plan_id: Optional[str]) -> NarrationPlan:
    stmt = select(NarrationPlan).where(
        NarrationPlan.tenant_id == user.tenant_id,
        NarrationPlan.session_id == session_id,
    )
    if plan_id:
        stmt = stmt.where(NarrationPlan.id == plan_id)
    else:
        stmt = stmt.where(NarrationPlan.status.in_(["ready", "presenting", "interrupted", "completed"]))
    plan = db.scalars(stmt.order_by(NarrationPlan.updated_at.desc())).first()
    if plan is None:
        raise HTTPException(status_code=404, detail="没有可播放的已批准宣讲方案。")
    if plan.status not in {"ready", "presenting", "interrupted", "completed"}:
        raise HTTPException(status_code=409, detail="宣讲方案尚未审稿批准。")
    return plan


def _upsert_playback_state(db: Session, plan: NarrationPlan, status: str, event: str) -> PlaybackSessionState:
    state = db.scalar(
        select(PlaybackSessionState).where(
            PlaybackSessionState.tenant_id == plan.tenant_id,
            PlaybackSessionState.session_id == plan.session_id,
        )
    )
    if state is None:
        state = PlaybackSessionState(
            tenant_id=plan.tenant_id,
            session_id=plan.session_id,
            plan_id=plan.id,
            status=status,
            last_event=event,
        )
        db.add(state)
    else:
        state.plan_id = plan.id
        state.status = status
        state.last_event = event
    db.commit()
    db.refresh(state)
    return state


def _record_playback_event(
    db: Session,
    tenant_id: str,
    session_id: str,
    plan_id: Optional[str],
    event_type: str,
    slide_index: int,
    segment_index: int,
    payload: dict,
) -> None:
    db.add(
        PlaybackEvent(
            tenant_id=tenant_id,
            session_id=session_id,
            plan_id=plan_id,
            event_type=event_type,
            slide_index=slide_index,
            segment_index=segment_index,
            payload_json=json.dumps(payload, ensure_ascii=False),
        )
    )
    db.commit()


def _loads(value: str, fallback):
    try:
        parsed = json.loads(value or "")
    except json.JSONDecodeError:
        return fallback
    return parsed if isinstance(parsed, type(fallback)) else fallback


@router.post("/stop", response_model=PresentationState)
async def stop_presentation(
    session_id: str = "default-presentation",
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
) -> PresentationState:
    visit_session = _ensure_visit_session(db, session_id, user)
    presentation = db.scalar(select(Presentation).where(Presentation.session_id == visit_session.id))
    if presentation is None:
        presentation = Presentation(
            tenant_id=visit_session.tenant_id,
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


@router.get("/scripts", response_model=list[SlideScriptRead])
async def list_slide_scripts(
    session_id: str,
    deck_id: str = "",
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
) -> list[SlideScriptRead]:
    tenant_id = user.tenant_id if user else "default-tenant"
    stmt = select(SlideScript).where(SlideScript.tenant_id == tenant_id, SlideScript.session_id == session_id)
    if deck_id:
        stmt = stmt.where(SlideScript.deck_id == deck_id)
    stmt = stmt.order_by(SlideScript.slide_index.asc())
    return [SlideScriptRead.model_validate(item) for item in db.scalars(stmt).all()]


@router.post("/scripts", response_model=SlideScriptRead)
async def upsert_slide_script(
    payload: SlideScriptUpsert,
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
) -> SlideScriptRead:
    tenant_id = user.tenant_id if user else "default-tenant"
    script = db.scalar(
        select(SlideScript).where(
            SlideScript.tenant_id == tenant_id,
            SlideScript.session_id == payload.session_id,
            SlideScript.deck_id == payload.deck_id,
            SlideScript.slide_index == payload.slide_index,
        )
    )
    if script is None:
        script = SlideScript(tenant_id=tenant_id, session_id=payload.session_id, deck_id=payload.deck_id, slide_index=payload.slide_index)
        db.add(script)
    script.title = payload.title
    script.script = payload.script
    db.commit()
    db.refresh(script)
    return SlideScriptRead.model_validate(script)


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
