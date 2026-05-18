from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field
from sqlalchemy import DateTime, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, ORMModel


class SubscriptionPlan(Base):
    """可配置套餐。"""

    __tablename__ = "subscription_plans"

    name: Mapped[str] = mapped_column(String(80), nullable=False)
    code: Mapped[str] = mapped_column(String(60), unique=True, index=True, nullable=False)
    monthly_price_cents: Mapped[int] = mapped_column(default=0, nullable=False)
    yearly_price_cents: Mapped[int] = mapped_column(default=0, nullable=False)
    currency: Mapped[str] = mapped_column(String(12), default="CNY", nullable=False)
    max_users: Mapped[int] = mapped_column(default=5, nullable=False)
    max_customers: Mapped[int] = mapped_column(default=200, nullable=False)
    features_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    active: Mapped[bool] = mapped_column(default=True, nullable=False)


class Subscription(Base):
    """租户订阅状态。"""

    __tablename__ = "subscriptions"

    tenant_id: Mapped[str] = mapped_column(String(36), unique=True, index=True, nullable=False)
    plan_id: Mapped[str] = mapped_column(String(36), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="trial", index=True, nullable=False)
    billing_cycle: Mapped[str] = mapped_column(String(20), default="monthly", nullable=False)
    trial_ends_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    current_period_ends_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    metadata_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)


class PaymentOrder(Base):
    """支付订单，首版用于支付宝沙箱/模拟闭环。"""

    __tablename__ = "payment_orders"

    tenant_id: Mapped[str] = mapped_column(String(36), index=True, nullable=False)
    plan_id: Mapped[str] = mapped_column(String(36), index=True, nullable=False)
    subscription_id: Mapped[Optional[str]] = mapped_column(String(36), index=True, nullable=True)
    provider: Mapped[str] = mapped_column(String(32), default="alipay", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pending", index=True, nullable=False)
    billing_cycle: Mapped[str] = mapped_column(String(20), default="monthly", nullable=False)
    amount_cents: Mapped[int] = mapped_column(default=0, nullable=False)
    currency: Mapped[str] = mapped_column(String(12), default="CNY", nullable=False)
    checkout_url: Mapped[str] = mapped_column(Text, default="", nullable=False)
    paid_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    metadata_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)


class PlanRead(ORMModel, BaseModel):
    id: str
    name: str
    code: str
    monthly_price_cents: int
    yearly_price_cents: int
    currency: str
    max_users: int
    max_customers: int
    features_json: str
    active: bool


class PlanUpsert(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    code: str = Field(min_length=1, max_length=60)
    monthly_price_cents: int = Field(ge=0)
    yearly_price_cents: int = Field(ge=0)
    max_users: int = Field(default=5, ge=1)
    max_customers: int = Field(default=200, ge=1)
    features_json: str = "[]"
    active: bool = True


class SubscriptionRead(ORMModel, BaseModel):
    id: str
    tenant_id: str
    plan_id: str
    status: str
    billing_cycle: str
    trial_ends_at: Optional[datetime]
    current_period_ends_at: Optional[datetime]


class PaymentOrderCreate(BaseModel):
    plan_id: str
    billing_cycle: str = Field(default="monthly", pattern="^(monthly|yearly)$")


class PaymentOrderRead(ORMModel, BaseModel):
    id: str
    tenant_id: str
    plan_id: str
    subscription_id: Optional[str]
    provider: str
    status: str
    billing_cycle: str
    amount_cents: int
    currency: str
    checkout_url: str
    paid_at: Optional[datetime]
