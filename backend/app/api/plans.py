from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.dependencies import get_db, require_admin
from app.models.account import User
from app.models.billing import PlanRead, PlanUpsert, SubscriptionPlan


router = APIRouter(prefix="/plans", tags=["Plans"])


@router.get("", response_model=list[PlanRead])
async def list_plans(db: Session = Depends(get_db)) -> list[PlanRead]:
    plans = db.scalars(select(SubscriptionPlan).where(SubscriptionPlan.active == True).order_by(SubscriptionPlan.monthly_price_cents.asc())).all()  # noqa: E712
    return [PlanRead.model_validate(plan) for plan in plans]


@router.post("", response_model=PlanRead)
async def upsert_plan(
    payload: PlanUpsert,
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> PlanRead:
    plan = db.scalar(select(SubscriptionPlan).where(SubscriptionPlan.code == payload.code))
    if plan is None:
        plan = SubscriptionPlan(code=payload.code, name=payload.name)
        db.add(plan)
    for key, value in payload.model_dump().items():
        setattr(plan, key, value)
    db.commit()
    db.refresh(plan)
    return PlanRead.model_validate(plan)
