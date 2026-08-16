from pydantic import BaseModel
from typing import Optional
from uuid import UUID
from datetime import datetime
from decimal import Decimal
from app.models.payment import PaymentStatus


class PaymentOrderCreate(BaseModel):
    course_id: UUID


class PaymentOrderOut(BaseModel):
    payment_id: UUID
    razorpay_order_id: str
    amount: int  # in paise
    currency: str
    course_name: str


class PaymentVerify(BaseModel):
    razorpay_order_id: str
    razorpay_payment_id: str
    razorpay_signature: str


class PaymentOut(BaseModel):
    id: UUID
    student_id: UUID
    course_id: UUID
    amount: Decimal
    status: PaymentStatus
    razorpay_order_id: Optional[str]
    razorpay_payment_id: Optional[str]
    paid_at: Optional[datetime]
    created_at: datetime
    course_name: Optional[str] = None

    class Config:
        from_attributes = True


class ManualPaymentMark(BaseModel):
    student_id: UUID
    course_id: UUID
    amount: Decimal
