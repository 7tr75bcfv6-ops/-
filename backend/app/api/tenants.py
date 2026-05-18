from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.dependencies import get_current_tenant, get_db, require_admin
from app.models.account import Tenant, TenantRead, TenantUpdate, User


router = APIRouter(prefix="/tenants", tags=["Tenants"])


@router.get("/current", response_model=TenantRead)
async def current_tenant(tenant: Tenant = Depends(get_current_tenant)) -> TenantRead:
    return TenantRead.model_validate(tenant)


@router.patch("/current", response_model=TenantRead)
async def update_current_tenant(
    payload: TenantUpdate,
    tenant: Tenant = Depends(get_current_tenant),
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> TenantRead:
    if payload.name is not None:
        tenant.name = payload.name.strip()
    db.commit()
    db.refresh(tenant)
    return TenantRead.model_validate(tenant)
