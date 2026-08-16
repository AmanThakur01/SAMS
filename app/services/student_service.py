from sqlalchemy.orm import Session
from sqlalchemy import func, text
from fastapi import HTTPException
from typing import List, Optional
from uuid import UUID
import json

from app.models.user import User, UserRole
from app.models.student import Student
from app.models.parent import Parent
from app.models.enrollment import Enrollment, EnrollmentStatus
from app.models.attendance import Attendance
from app.models.attendance_session import AttendanceSession
from app.models.leave import Leave
from app.models.notification import Notification
from app.models.payment import Payment
from app.models.course import Course
from app.schemas.student import StudentCreate, StudentUpdate
from app.utils.password_handler import hash_password
from app.utils.validators import generate_roll_number
from app.services.cloudinary_service import upload_base64_image
from app.ai.face_recognition_service import encode_face_from_base64


def _next_roll_number(db: Session) -> str:
    count = db.query(func.count(Student.id)).scalar() or 0
    return generate_roll_number(count + 1)


def create_student(data: StudentCreate, db: Session) -> Student:
    existing = db.query(User).filter(User.email == data.email.lower()).first()
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")

    user = User(
        email=data.email.lower(),
        password_hash=hash_password(data.password),
        role=UserRole.student,
    )
    db.add(user)
    db.flush()

    photo_url = None
    face_encoding_str = None
    if data.photo_base64:
        photo_url = upload_base64_image(data.photo_base64)
        try:
            encoding = encode_face_from_base64(data.photo_base64)
            if encoding:
                face_encoding_str = encoding if isinstance(encoding, str) else json.dumps(encoding)
        except Exception as e:
            print(f"Face encoding error (non-fatal): {e}")

    student = Student(
        user_id=user.id,
        roll_number=_next_roll_number(db),
        full_name=data.full_name,
        date_of_birth=data.date_of_birth,
        gender=data.gender,
        phone=data.phone,
        address=data.address,
        photo_url=photo_url,
        face_encoding=face_encoding_str,
        dress_color_lower_hsv=data.dress_color_lower_hsv,
        dress_color_upper_hsv=data.dress_color_upper_hsv,
        dress_color_name=data.dress_color_name,
    )
    db.add(student)
    db.flush()

    if data.parent:
        db.add(Parent(student_id=student.id, **data.parent.dict()))

    if data.course_ids:
        for course_id in data.course_ids:
            course = db.query(Course).filter(Course.id == course_id, Course.is_active == True).first()
            if course:
                db.add(Enrollment(student_id=student.id, course_id=course_id, status=EnrollmentStatus.approved))

    db.commit()
    db.refresh(student)
    return student


def update_student(student_id: UUID, data: StudentUpdate, db: Session) -> Student:
    student = db.query(Student).filter(Student.id == student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")

    if data.photo_base64:
        photo_url = upload_base64_image(data.photo_base64)
        if photo_url:
            student.photo_url = photo_url
        try:
            encoding = encode_face_from_base64(data.photo_base64)
            if encoding:
                student.face_encoding = encoding if isinstance(encoding, str) else json.dumps(encoding)
        except Exception as e:
            print(f"Face re-encoding error (non-fatal): {e}")

    for key, value in data.dict(exclude_unset=True, exclude={"photo_base64"}).items():
        setattr(student, key, value)

    db.commit()
    db.refresh(student)
    return student


def delete_student(student_id: UUID, db: Session):
    """
    Delete student and all related data using raw SQL DELETE statements
    in the correct foreign-key order.

    We avoid SQLAlchemy ORM cascade here because it tries to SET user_id=NULL
    on the students table before deleting the user, which violates NOT NULL.
    Raw DELETE bypasses that ORM behaviour entirely.
    """
    # First confirm the student exists and get user_id
    student = db.query(Student).filter(Student.id == student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")

    user_id = student.user_id
    sid = str(student_id)
    uid = str(user_id)

    try:
        # Use raw SQL to guarantee correct order with no ORM interference
        db.execute(text("DELETE FROM notifications WHERE student_id = :sid"), {"sid": sid})
        db.execute(text("DELETE FROM payments WHERE student_id = :sid"), {"sid": sid})
        db.execute(text("UPDATE leaves SET decided_by = NULL WHERE decided_by = :uid"), {"uid": uid})
        db.execute(text("DELETE FROM leaves WHERE student_id = :sid"), {"sid": sid})
        db.execute(text("DELETE FROM attendance WHERE student_id = :sid"), {"sid": sid})
        db.execute(text("DELETE FROM enrollments WHERE student_id = :sid"), {"sid": sid})
        db.execute(text("DELETE FROM parents WHERE student_id = :sid"), {"sid": sid})
        db.execute(text("DELETE FROM students WHERE id = :sid"), {"sid": sid})
        db.execute(text("DELETE FROM users WHERE id = :uid"), {"uid": uid})
        db.commit()

    except Exception as e:
        db.rollback()
        print(f"Delete student error: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to delete student: {str(e)}")


def get_student_by_user_id(user_id: UUID, db: Session) -> Optional[Student]:
    return db.query(Student).filter(Student.user_id == user_id).first()


def get_all_students(db: Session, skip: int = 0, limit: int = 100) -> List[Student]:
    return db.query(Student).offset(skip).limit(limit).all()


def get_student_by_id(student_id: UUID, db: Session) -> Optional[Student]:
    return db.query(Student).filter(Student.id == student_id).first()
