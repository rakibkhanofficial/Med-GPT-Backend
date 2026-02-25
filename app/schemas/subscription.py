from pydantic import BaseModel, Field
from typing import Optional, List, Dict
from datetime import datetime

class PlanFeature(BaseModel):
    name: str
    description: Optional[str] = None
    included: bool = True
    limit: Optional[Dict] = None

class Plan(BaseModel):
    id: str
    name: str
    price: float
    currency: str
    interval: str
    popular: bool = False
    features: List[str]
    limits: Dict

class SubscribeRequest(BaseModel):
    plan_id: str
    interval: str = "month"
    payment_method: str
    payment_details: Dict

class SubscriptionResponse(BaseModel):
    id: str
    plan: str
    status: str
    start_date: datetime
    expiry_date: datetime
    auto_renew: bool
    cancel_at_period_end: bool = False
    features: List[str]
    usage: Optional[Dict] = None
    next_billing_date: Optional[datetime] = None
    next_billing_amount: Optional[float] = None

class InvoiceResponse(BaseModel):
    id: str
    amount: float
    currency: str
    status: str
    paid_at: Optional[datetime] = None
    created_at: datetime