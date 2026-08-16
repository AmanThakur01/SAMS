from pydantic import BaseModel
from typing import Optional, List
from uuid import UUID
from datetime import date, datetime
from app.models.attendance import AttendanceStatus, MarkedBy


class AttendanceSessionCreate(BaseModel):
    course_id: UUID


class AttendanceSessionOut(BaseModel):
    id: UUID
    course_id: UUID
    admin_id: UUID
    date: date
    start_time: datetime
    end_time: Optional[datetime]
    status: str

    class Config:
        from_attributes = True


class AttendanceOut(BaseModel):
    id: UUID
    student_id: UUID
    course_id: UUID
    session_id: UUID
    date: date
    status: AttendanceStatus
    dress_compliant: Optional[bool]
    confidence_score: Optional[float]
    marked_by: MarkedBy
    marked_at: datetime
    student_name: Optional[str] = None
    roll_number: Optional[str] = None

    class Config:
        from_attributes = True


class ManualAttendanceCreate(BaseModel):
    student_id: UUID
    session_id: UUID
    status: AttendanceStatus
    dress_compliant: Optional[bool] = None


class AttendanceFilter(BaseModel):
    course_id: Optional[UUID] = None
    from_date: Optional[date] = None
    to_date: Optional[date] = None
    status: Optional[AttendanceStatus] = None


class FrameProcessResult(BaseModel):
    student_id: Optional[UUID]
    student_name: Optional[str]
    roll_number: Optional[str]
    photo_url: Optional[str]
    confidence_score: float
    status: AttendanceStatus
    dress_compliant: Optional[bool]
    dress_color_name: Optional[str]
    message: str
