from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password, verify_password
from app.dependencies import get_current_tenant, get_current_user, get_db, issue_token, normalize_email, slugify_tenant
from app.models.account import AuthResponse, LoginRequest, RegisterRequest, Tenant, TenantRead, User, UserRead
from app.models.billing import Subscription, SubscriptionPlan


router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post("/register", response_model=AuthResponse)
async def register(payload: RegisterRequest, db: Session = Depends(get_db)) -> AuthResponse:
    email = normalize_email(payload.email)
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(status_code=409, detail="该邮箱已注册。")

    slug_base = slugify_tenant(payload.tenant_name)
    slug = slug_base
    index = 2
    while db.scalar(select(Tenant).where(Tenant.slug == slug)):
        slug = f"{slug_base}-{index}"
        index += 1

    trial_ends_at = datetime.utcnow() + timedelta(days=7)
    tenant = Tenant(name=payload.tenant_name.strip(), slug=slug, status="trial", trial_ends_at=trial_ends_at)
    db.add(tenant)
    db.flush()

    user = User(
        tenant_id=tenant.id,
        name=payload.name.strip(),
        email=email,
        phone=payload.phone,
        role="owner",
        password_hash=hash_password(payload.password),
    )
    db.add(user)

    plan = _ensure_professional_plan(db)
    db.add(
        Subscription(
            tenant_id=tenant.id,
            plan_id=plan.id,
            status="trial",
            billing_cycle="yearly",
            trial_ends_at=trial_ends_at,
        )
    )
    db.commit()
    db.refresh(tenant)
    db.refresh(user)

    return AuthResponse(access_token=issue_token(user), tenant=TenantRead.model_validate(tenant), user=UserRead.model_validate(user))


@router.post("/login", response_model=AuthResponse)
async def login(payload: LoginRequest, db: Session = Depends(get_db)) -> AuthResponse:
    email = normalize_email(payload.email)
    user = db.scalar(select(User).where(User.email == email))
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="邮箱或密码不正确。")
    if user.status != "active":
        raise HTTPException(status_code=403, detail="账号不可用。")
    user.last_login_at = datetime.utcnow()
    tenant = db.get(Tenant, user.tenant_id)
    if tenant is None:
        raise HTTPException(status_code=403, detail="账号团队不存在。")
    db.commit()
    return AuthResponse(access_token=issue_token(user), tenant=TenantRead.model_validate(tenant), user=UserRead.model_validate(user))


@router.get("/me", response_model=AuthResponse)
async def me(
    tenant: Tenant = Depends(get_current_tenant),
    user: User = Depends(get_current_user),
) -> AuthResponse:
    return AuthResponse(access_token=issue_token(user), tenant=TenantRead.model_validate(tenant), user=UserRead.model_validate(user))


def _ensure_professional_plan(db: Session) -> SubscriptionPlan:
    plan = db.scalar(select(SubscriptionPlan).where(SubscriptionPlan.code == "professional"))
    if plan:
        return plan
    plan = SubscriptionPlan(
        name="专业版",
        code="professional",
        monthly_price_cents=9800,
        yearly_price_cents=98000,
        max_users=20,
        max_customers=2000,
        features_json='["客户池","AI宣讲","知识库问答","客户洞察","音视频远程支援"]',
    )
    db.add(plan)
    db.flush()
    return plan
