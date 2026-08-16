import uuid
from datetime import datetime
from sqlalchemy import Column, DateTime, String, Text, Boolean, Enum, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from app.database import Base
import enum


class NotificationType(str, enum.Enum):
    holiday = "holiday"
    cancellation = "cancellation"
    custom = "custom"
    leave_status = "leave_status"
    fee = "fee"
    attendance = "attendance"


class RecipientType(str, enum.Enum):
    all = "all"
    course = "course"
    individual = "individual"


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    type = Column(Enum(NotificationType), nullable=False)
    title = Column(String(300), nullable=False)
    message = Column(Text, nullable=False)
    recipient_type = Column(Enum(RecipientType), nullable=False)
    course_id = Column(UUID(as_uuid=True), ForeignKey("courses.id"), nullable=True)
    student_id = Column(UUID(as_uuid=True), ForeignKey("students.id"), nullable=True)
    created_by = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    is_read = Column(Boolean, default=False, nullable=False)

    # Relationships
    course = relationship("Course", back_populates="notifications", foreign_keys=[course_id])
    student = relationship("Student", back_populates="notifications", foreign_keys=[student_id])
    creator = relationship("User", back_populates="created_notifications")

    def __repr__(self):
        return f"<Notification {self.type} - {self.title}>"
