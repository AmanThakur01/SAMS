from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import List
from uuid import UUID

from app.database import get_db
from app.middleware.auth_middleware import get_current_user, require_admin
from app.models.user import User
from app.models.course import Course
from app.models.enrollment import Enrollment, EnrollmentStatus
from app.models.student import Student
from app.schemas.course import CourseCreate, CourseUpdate, CourseOut, EnrollmentCreate, EnrollmentOut, EnrollmentDecision
from app.services.student_service import get_student_by_user_id

router = APIRouter()


@router.post("/", response_model=CourseOut)
def create_course(
    data: CourseCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    course = Course(created_by=current_user.id, **data.dict())
    db.add(course)
    db.commit()
    db.refresh(course)
    return _enrich_course(course, db)


@router.get("/", response_model=List[CourseOut])
def list_courses(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    courses = db.query(Course).filter(Course.is_active == True).all()
    return [_enrich_course(c, db) for c in courses]


@router.get("/{course_id}", response_model=CourseOut)
def get_course(
    course_id: UUID,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    course = db.query(Course).filter(Course.id == course_id).first()
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")
    return _enrich_course(course, db)


@router.put("/{course_id}", response_model=CourseOut)
def update_course(
    course_id: UUID,
    data: CourseUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    course = db.query(Course).filter(Course.id == course_id).first()
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")
    for key, value in data.dict(exclude_unset=True).items():
        setattr(course, key, value)
    db.commit()
    db.refresh(course)
    return _enrich_course(course, db)


@router.delete("/{course_id}")
def archive_course(
    course_id: UUID,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    course = db.query(Course).filter(Course.id == course_id).first()
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")
    course.is_active = False
    db.commit()
    return {"message": "Course archived"}


@router.post("/enroll", response_model=EnrollmentOut)
def enroll_in_course(
    data: EnrollmentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    student = get_student_by_user_id(current_user.id, db)
    if not student:
        raise HTTPException(status_code=404, detail="Student profile not found")

    existing = db.query(Enrollment).filter(
        Enrollment.student_id == student.id,
        Enrollment.course_id == data.course_id,
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="Already enrolled in this course")

    enrollment = Enrollment(
        student_id=student.id,
        course_id=data.course_id,
        status=EnrollmentStatus.pending,
    )
    db.add(enrollment)
    db.commit()
    db.refresh(enrollment)
    return enrollment


@router.get("/my/enrollments", response_model=List[EnrollmentOut])
def my_enrollments(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    student = get_student_by_user_id(current_user.id, db)
    if not student:
        raise HTTPException(status_code=404, detail="Student profile not found")
    return db.query(Enrollment).filter(Enrollment.student_id == student.id).all()


@router.get("/{course_id}/enrollments")
def course_enrollments(
    course_id: UUID,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    enrollments = db.query(Enrollment).filter(
        Enrollment.course_id == course_id,
        Enrollment.status == EnrollmentStatus.approved,
    ).all()
    result = []
    for e in enrollments:
        s = e.student
        result.append({
            "enrollment_id": str(e.id),
            "student_id": str(s.id),
            "roll_number": s.roll_number,
            "full_name": s.full_name,
            "photo_url": s.photo_url,
        })
    return result


@router.put("/enrollments/{enrollment_id}/decide")
def decide_enrollment(
    enrollment_id: UUID,
    data: EnrollmentDecision,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    enrollment = db.query(Enrollment).filter(Enrollment.id == enrollment_id).first()
    if not enrollment:
        raise HTTPException(status_code=404, detail="Enrollment not found")
    if data.status not in ("approved", "rejected"):
        raise HTTPException(status_code=400, detail="Status must be approved or rejected")
    enrollment.status = EnrollmentStatus(data.status)
    db.commit()
    return {"message": f"Enrollment {data.status}"}


def _enrich_course(course: Course, db: Session) -> dict:
    enrolled_count = db.query(func.count(Enrollment.id)).filter(
        Enrollment.course_id == course.id,
        Enrollment.status == EnrollmentStatus.approved,
    ).scalar() or 0

    return {
        "id": course.id,
        "name": course.name,
        "description": course.description,
        "schedule": course.schedule,
        "instructor_name": course.instructor_name,
        "fee_amount": course.fee_amount,
        "total_classes": course.total_classes,
        "is_active": course.is_active,
        "created_at": course.created_at,
        "enrolled_count": enrolled_count,
    }
