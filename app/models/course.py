import uuid
from datetime import datetime
from sqlalchemy import Column, String, Boolean, DateTime, Text, Integer, Numeric, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from app.database import Base


class Course(Base):
    __tablename__ = "courses"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)
    schedule = Column(String(200), nullable=True)  # e.g. "Mon/Wed/Fri 10:00-11:00"
    instructor_name = Column(String(200), nullable=True)
    fee_amount = Column(Numeric(10, 2), default=0.00, nullable=False)
    total_classes = Column(Integer, default=0, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_by = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # Relationships
    creator = relationship("User", back_populates="created_courses", foreign_keys=[created_by])
    enrollments = relationship("Enrollment", back_populates="course", cascade="all, delete-orphan")
    attendance_sessions = relationship("AttendanceSession", back_populates="course")
    attendance_records = relationship("Attendance", back_populates="course")
    payments = relationship("Payment", back_populates="course")
    notifications = relationship("Notification", back_populates="course", foreign_keys="Notification.course_id")

    def __repr__(self):
        return f"<Course {self.name}>"
