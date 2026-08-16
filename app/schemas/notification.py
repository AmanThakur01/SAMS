from pydantic import BaseModel
from typing import Optional
from uuid import UUID
from datetime import datetime
from app.models.notification import NotificationType, RecipientType


class NotificationCreate(BaseModel):
    type: NotificationType
    title: str
    message: str
    recipient_type: RecipientType
    course_id: Optional[UUID] = None
    student_id: Optional[UUID] = None


class NotificationOut(BaseModel):
    id: UUID
    type: NotificationType
    title: str
    message: str
    recipient_type: RecipientType
    course_id: Optional[UUID]
    student_id: Optional[UUID]
    created_at: datetime
    is_read: bool

    class Config:
        from_attributes = True
