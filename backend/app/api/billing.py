from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.dependencies import get_current_tenant, get_current_user, get_db
from app.models.account import Tenant, User
from app.models.billing import PaymentOrder, PaymentOrderCreate, PaymentOrderRead, Subscription, SubscriptionRead, SubscriptionPlan


router = APIRouter(prefix="/billing", tags=["Billing"])


@router.get("/subscription", response_model=SubscriptionRead)
async def current_subscription(
    tenant: Tenant = Depends(get_current_tenant),
    db: Session = Depends(get_db),
) -> SubscriptionRead:
    subscription = db.scalar(select(Subscription).where(Subscription.tenant_id == tenant.id))
    if subscription is None:
        raise HTTPException(status_code=404, detail="当前团队没有订阅。")
    return SubscriptionRead.model_validate(subscription)


@router.post("/orders", response_model=PaymentOrderRead)
async def create_order(
    payload: PaymentOrderCreate,
    tenant: Tenant = Depends(get_current_tenant),
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PaymentOrderRead:
    plan = db.get(SubscriptionPlan, payload.plan_id)
    if plan is None:
        raise HTTPException(status_code=404, detail="套餐不存在。")
    amount = plan.yearly_price_cents if payload.billing_cycle == "yearly" else plan.monthly_price_cents
    subscription = db.scalar(select(Subscription).where(Subscription.tenant_id == tenant.id))
    order = PaymentOrder(
        tenant_id=tenant.id,
        plan_id=plan.id,
        subscription_id=subscription.id if subscription else None,
        billing_cycle=payload.billing_cycle,
        amount_cents=amount,
        checkout_url=f"/api/v1/billing/orders/{{order_id}}/simulate-pay",
    )
    db.add(order)
    db.flush()
    order.checkout_url = f"/api/v1/billing/orders/{order.id}/simulate-pay"
    db.commit()
    db.refresh(order)
    return PaymentOrderRead.model_validate(order)


@router.post("/orders/{order_id}/simulate-pay", response_model=PaymentOrderRead)
async def simulate_alipay_payment(
    order_id: str,
    tenant: Tenant = Depends(get_current_tenant),
    db: Session = Depends(get_db),
) -> PaymentOrderRead:
    order = db.get(PaymentOrder, order_id)
    if order is None or order.tenant_id != tenant.id:
        raise HTTPException(status_code=404, detail="订单不存在。")
    plan = db.get(SubscriptionPlan, order.plan_id)
    if plan is None:
        raise HTTPException(status_code=404, detail="套餐不存在。")
    subscription = db.scalar(select(Subscription).where(Subscription.tenant_id == tenant.id))
    if subscription is None:
        subscription = Subscription(tenant_id=tenant.id, plan_id=plan.id)
        db.add(subscription)
        db.flush()
    months = 12 if order.billing_cycle == "yearly" else 1
    subscription.plan_id = plan.id
    subscription.status = "active"
    subscription.billing_cycle = order.billing_cycle
    subscription.current_period_ends_at = datetime.utcnow() + timedelta(days=30 * months)
    order.subscription_id = subscription.id
    order.status = "paid"
    order.paid_at = datetime.utcnow()
    tenant.status = "active"
    db.commit()
    db.refresh(order)
    return PaymentOrderRead.model_validate(order)
