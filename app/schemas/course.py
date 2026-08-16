from pydantic import BaseModel
from typing import Optional
from uuid import UUID
from datetime import datetime
from decimal import Decimal


class CourseCreate(BaseModel):
    name: str
    description: Optional[str] = None
    schedule: Optional[str] = None
    instructor_name: Optional[str] = None
    fee_amount: Decimal = Decimal("0.00")
    total_classes: int = 0


class CourseUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    schedule: Optional[str] = None
    instructor_name: Optional[str] = None
    fee_amount: Optional[Decimal] = None
    total_classes: Optional[int] = None
    is_active: Optional[bool] = None


class CourseOut(BaseModel):
    id: UUID
    name: str
    description: Optional[str]
    schedule: Optional[str]
    instructor_name: Optional[str]
    fee_amount: Decimal
    total_classes: int
    is_active: bool
    created_at: datetime
    enrolled_count: Optional[int] = 0

    class Config:
        from_attributes = True


class EnrollmentCreate(BaseModel):
    course_id: UUID


class EnrollmentOut(BaseModel):
    id: UUID
    student_id: UUID
    course_id: UUID
    status: str
    enrolled_at: datetime
    course: Optional[CourseOut] = None

    class Config:
        from_attributes = True


class EnrollmentDecision(BaseModel):
    status: str  # approved or rejected
