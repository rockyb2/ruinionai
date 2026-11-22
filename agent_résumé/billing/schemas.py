from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class SubscriptionPlanRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    code: str
    name: str
    price_xof: int
    included_minutes: int
    max_members: int
    billing_interval: Literal["once", "monthly"]
    is_active: bool


class SubscriptionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    organization_id: int
    plan_id: str
    status: Literal["active", "expired", "canceled"]
    starts_at: datetime
    ends_at: Optional[datetime] = None
    auto_renew: bool
    created_at: datetime


class CreditGrantRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    source: Literal["trial", "subscription", "topup", "adjustment"]
    total_seconds: int
    consumed_seconds: int
    reserved_seconds: int
    expires_at: Optional[datetime] = None
    created_at: datetime


class BillingUsageRead(BaseModel):
    subscription: SubscriptionRead
    plan: SubscriptionPlanRead
    total_seconds: int = Field(ge=0)
    consumed_seconds: int = Field(ge=0)
    reserved_seconds: int = Field(ge=0)
    available_seconds: int = Field(ge=0)
    usage_percent: float = Field(ge=0, le=100)
    grants: List[CreditGrantRead]


class PaymentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    provider: str
    provider_reference: str
    amount_xof: int
    currency: str
    payment_type: Literal["subscription", "topup"]
    status: Literal["pending", "success", "failed", "refunded"]
    paid_at: Optional[datetime] = None
    created_at: datetime


class PaymentProviderStatus(BaseModel):
    configured: bool
    provider: Optional[str] = None
    message: str


class PaymentInitializeRequest(BaseModel):
    plan_code: Literal["ESSENTIAL"]
    payment_method: Literal["wave", "orange", "mtn", "moov", "djamo"] = "wave"
    
    
    
class PaymentSessionRead(BaseModel):
    payment_id: str
    reference: str
    authorization_url: str
