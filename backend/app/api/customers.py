from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.dependencies import get_current_user, get_db
from app.models.account import User
from app.models.customer import Customer, CustomerCreate, CustomerRead, CustomerUpdate


router = APIRouter(prefix="/customers", tags=["Customers"])


@router.get("", response_model=list[CustomerRead])
async def list_customers(
    q: str = "",
    stage: str = "",
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[CustomerRead]:
    stmt = select(Customer).where(Customer.tenant_id == user.tenant_id)
    if q.strip():
        keyword = f"%{q.strip()}%"
        stmt = stmt.where(or_(Customer.name.like(keyword), Customer.company.like(keyword), Customer.contact_name.like(keyword)))
    if stage.strip():
        stmt = stmt.where(Customer.stage == stage.strip())
    stmt = stmt.order_by(Customer.updated_at.desc()).limit(200)
    return [CustomerRead.model_validate(item) for item in db.scalars(stmt).all()]


@router.post("", response_model=CustomerRead)
async def create_customer(
    payload: CustomerCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CustomerRead:
    customer = Customer(**payload.model_dump(), tenant_id=user.tenant_id, owner_id=user.id, source="manual")
    db.add(customer)
    db.commit()
    db.refresh(customer)
    return CustomerRead.model_validate(customer)


@router.get("/{customer_id}", response_model=CustomerRead)
async def get_customer(
    customer_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CustomerRead:
    customer = _customer_or_404(db, customer_id, user.tenant_id)
    return CustomerRead.model_validate(customer)


@router.patch("/{customer_id}", response_model=CustomerRead)
async def update_customer(
    customer_id: str,
    payload: CustomerUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CustomerRead:
    customer = _customer_or_404(db, customer_id, user.tenant_id)
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(customer, key, value)
    db.commit()
    db.refresh(customer)
    return CustomerRead.model_validate(customer)


def _customer_or_404(db: Session, customer_id: str, tenant_id: str) -> Customer:
    customer = db.get(Customer, customer_id)
    if customer is None or customer.tenant_id != tenant_id:
        raise HTTPException(status_code=404, detail="客户不存在。")
    return customer
