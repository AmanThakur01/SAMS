import uuid
from sqlalchemy import Column, String, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from app.database import Base


class Parent(Base):
    __tablename__ = "parents"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    student_id = Column(UUID(as_uuid=True), ForeignKey("students.id", ondelete="CASCADE"), nullable=False, unique=True)
    father_name = Column(String(200), nullable=True)
    mother_name = Column(String(200), nullable=True)
    father_mobile = Column(String(20), nullable=True)
    mother_mobile = Column(String(20), nullable=True)
    father_email = Column(String(255), nullable=True)
    mother_email = Column(String(255), nullable=True)

    # Relationships
    student = relationship("Student", back_populates="parent")

    def __repr__(self):
        return f"<Parent of student_id={self.student_id}>"
