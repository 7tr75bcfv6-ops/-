from __future__ import annotations

import json
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.meeting_notes import MeetingNotesGenerator
from app.dependencies import get_current_user, get_db, get_llm_service
from app.models.account import User
from app.models.customer import Customer
from app.models.session import AnalyticsReport, Session as VisitSession, SessionCreate, SessionEndRequest, SessionRead
from app.services.llm_service import LLMService


router = APIRouter(prefix="/sessions", tags=["Sessions"])


@router.get("", response_model=list[SessionRead])
async def list_sessions(
    customer_id: str = "",
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[SessionRead]:
    stmt = select(VisitSession).where(VisitSession.tenant_id == user.tenant_id)
    if customer_id:
        stmt = stmt.where(VisitSession.customer_id == customer_id)
    stmt = stmt.order_by(VisitSession.updated_at.desc()).limit(200)
    return [SessionRead.model_validate(item) for item in db.scalars(stmt).all()]


@router.post("", response_model=SessionRead)
async def create_session(
    payload: SessionCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SessionRead:
    customer = db.get(Customer, payload.customer_id)
    if customer is None or customer.tenant_id != user.tenant_id:
        raise HTTPException(status_code=404, detail="客户不存在。")
    visit = VisitSession(
        tenant_id=user.tenant_id,
        owner_id=user.id,
        customer_id=customer.id,
        title=payload.title,
        visit_type=payload.visit_type,
        location=payload.location,
        status="active",
    )
    db.add(visit)
    db.commit()
    db.refresh(visit)
    return SessionRead.model_validate(visit)


@router.get("/{session_id}", response_model=SessionRead)
async def get_session(
    session_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SessionRead:
    visit = _session_or_404(db, session_id, user.tenant_id)
    return SessionRead.model_validate(visit)


@router.post("/{session_id}/end", response_model=SessionRead)
async def end_session(
    session_id: str,
    payload: SessionEndRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    llm_service: LLMService = Depends(get_llm_service),
) -> SessionRead:
    visit = _session_or_404(db, session_id, user.tenant_id)
    generator = MeetingNotesGenerator(llm_service=llm_service, db=db)
    await generator.generate(session_id=visit.id, extra_notes=payload.extra_notes)
    db.refresh(visit)
    visit.status = "completed"
    visit.end_time = datetime.utcnow()
    db.commit()
    db.refresh(visit)
    return SessionRead.model_validate(visit)


@router.get("/{session_id}/insight")
async def session_insight(
    session_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    visit = _session_or_404(db, session_id, user.tenant_id)
    report = db.scalar(
        select(AnalyticsReport)
        .where(AnalyticsReport.session_id == visit.id)
        .order_by(AnalyticsReport.created_at.desc())
    )
    if report is None:
        return {
            "summary": visit.summary or "暂无洞察，请先完成问答或结束拜访生成纪要。",
            "lead_score": 50,
            "pain_points": [],
            "risks": [],
            "action_items": [],
        }
    return {
        "summary": _json_or_text(report.summary),
        "lead_score": report.lead_score,
        "pain_points": _json_list(report.pain_points_json),
        "opportunities": _json_list(report.opportunities_json),
        "risks": _json_list(report.risks_json),
        "action_items": _json_list(report.action_items_json),
    }


def _session_or_404(db: Session, session_id: str, tenant_id: str) -> VisitSession:
    visit = db.get(VisitSession, session_id)
    if visit is None or visit.tenant_id != tenant_id:
        raise HTTPException(status_code=404, detail="会话不存在。")
    return visit


def _json_list(value: str) -> list[str]:
    try:
        data = json.loads(value or "[]")
        return data if isinstance(data, list) else []
    except json.JSONDecodeError:
        return []


def _json_or_text(value: Optional[str]):
    if not value:
        return ""
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        return value
