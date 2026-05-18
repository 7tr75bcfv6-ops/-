from __future__ import annotations

import json
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.dependencies import get_current_user, get_db, get_voice_service
from app.models.account import User
from app.models.narration import AvatarRenderJob, AvatarRenderJobRead, NarrationPlan
from app.services.avatar_provider import MockAvatarProvider
from app.services.voice_service import VoiceService


router = APIRouter(prefix="/avatar", tags=["Avatar"])


class AvatarRenderJobCreate(BaseModel):
    plan_id: str
    voice_style_id: str = Field(default="professional_consultant", max_length=64)


@router.post("/render-jobs", response_model=AvatarRenderJobRead)
async def create_render_job(
    payload: AvatarRenderJobCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    voice_service: VoiceService = Depends(get_voice_service),
) -> AvatarRenderJobRead:
    plan = db.get(NarrationPlan, payload.plan_id)
    if plan is None or plan.tenant_id != user.tenant_id:
        raise HTTPException(status_code=404, detail="宣讲方案不存在。")

    job = await create_mock_avatar_job(db, plan, payload.voice_style_id, voice_service)
    return serialize_render_job(job)


@router.get("/render-jobs/{plan_id}", response_model=AvatarRenderJobRead)
async def get_render_job(
    plan_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AvatarRenderJobRead:
    plan = db.get(NarrationPlan, plan_id)
    if plan is None or plan.tenant_id != user.tenant_id:
        raise HTTPException(status_code=404, detail="宣讲方案不存在。")
    job = db.scalar(
        select(AvatarRenderJob).where(
            AvatarRenderJob.tenant_id == user.tenant_id,
            AvatarRenderJob.plan_id == plan_id,
        )
    )
    if job is None:
        raise HTTPException(status_code=404, detail="数字人渲染任务不存在。")
    return serialize_render_job(job)


async def create_mock_avatar_job(
    db: Session,
    plan: NarrationPlan,
    voice_style_id: str | None = None,
    voice_service: VoiceService | None = None,
) -> AvatarRenderJob:
    plan_document = _loads(plan.plan_json, {})
    provider = MockAvatarProvider(voice_service=voice_service, voice_style_id=voice_style_id or plan.voice_style_id)
    assets = await provider.render(plan, plan_document)
    job = db.scalar(
        select(AvatarRenderJob).where(
            AvatarRenderJob.tenant_id == plan.tenant_id,
            AvatarRenderJob.plan_id == plan.id,
        )
    )
    if job is None:
        job = AvatarRenderJob(
            tenant_id=plan.tenant_id,
            session_id=plan.session_id,
            plan_id=plan.id,
            provider=provider.provider_name,
        )
        db.add(job)
    job.status = "ready"
    job.voice_style_id = voice_style_id or plan.voice_style_id
    job.assets_json = json.dumps(assets, ensure_ascii=False)
    job.error_message = None
    job.completed_at = datetime.utcnow()
    db.commit()
    db.refresh(job)
    return job


def serialize_render_job(job: AvatarRenderJob) -> AvatarRenderJobRead:
    return AvatarRenderJobRead(
        id=job.id,
        tenant_id=job.tenant_id,
        session_id=job.session_id,
        plan_id=job.plan_id,
        provider=job.provider,
        status=job.status,
        voice_style_id=job.voice_style_id,
        assets=_loads(job.assets_json, []),
        error_message=job.error_message,
        completed_at=job.completed_at,
    )


def _loads(value: str, fallback):
    try:
        parsed = json.loads(value or "")
    except json.JSONDecodeError:
        return fallback
    return parsed if isinstance(parsed, type(fallback)) else fallback
