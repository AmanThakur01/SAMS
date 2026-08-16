import uuid
from datetime import datetime
from sqlalchemy import Column, DateTime, Date, Enum, ForeignKey, Boolean, Float
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from app.database import Base
import enum


class AttendanceStatus(str, enum.Enum):
    present = "present"
    absent = "absent"
    late = "late"
    excused = "excused"


class MarkedBy(str, enum.Enum):
    ai = "ai"
    manual = "manual"


class Attendance(Base):
    __tablename__ = "attendance"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    student_id = Column(UUID(as_uuid=True), ForeignKey("students.id", ondelete="CASCADE"), nullable=False)
    course_id = Column(UUID(as_uuid=True), ForeignKey("courses.id", ondelete="CASCADE"), nullable=False)
    session_id = Column(UUID(as_uuid=True), ForeignKey("attendance_sessions.id", ondelete="CASCADE"), nullable=False)
    date = Column(Date, default=datetime.utcnow().date, nullable=False)
    status = Column(Enum(AttendanceStatus), default=AttendanceStatus.absent, nullable=False)
    dress_compliant = Column(Boolean, nullable=True)
    confidence_score = Column(Float, nullable=True)
    marked_by = Column(Enum(MarkedBy), default=MarkedBy.ai, nullable=False)
    marked_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    student = relationship("Student", back_populates="attendance_records")
    course = relationship("Course", back_populates="attendance_records")
    session = relationship("AttendanceSession", back_populates="attendance_records")

    def __repr__(self):
        return f"<Attendance student={self.student_id} date={self.date} status={self.status}>"
