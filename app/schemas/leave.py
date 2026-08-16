from pydantic import BaseModel
from typing import Optional
from uuid import UUID
from datetime import date, datetime
from app.models.leave import LeaveStatus


class LeaveCreate(BaseModel):
    from_date: date
    to_date: date
    reason: str
    document_url: Optional[str] = None


class LeaveDecision(BaseModel):
    status: LeaveStatus
    admin_remark: Optional[str] = None


class LeaveOut(BaseModel):
    id: UUID
    student_id: UUID
    from_date: date
    to_date: date
    reason: str
    document_url: Optional[str]
    status: LeaveStatus
    admin_remark: Optional[str]
    applied_at: datetime
    decided_at: Optional[datetime]
    student_name: Optional[str] = None
    roll_number: Optional[str] = None

    class Config:
        from_attributes = True
