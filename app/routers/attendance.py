from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List, Optional
from uuid import UUID
from datetime import date

from app.database import get_db
from app.middleware.auth_middleware import get_current_user, require_admin
from app.models.user import User
from app.schemas.attendance import (
    AttendanceSessionCreate, AttendanceSessionOut,
    AttendanceOut, ManualAttendanceCreate,
)
from app.services.attendance_service import (
    start_session, end_session, manual_attendance,
    get_student_attendance, get_course_attendance_percentage,
)
from app.services.student_service import get_student_by_user_id
from app.models.attendance import Attendance
from app.models.student import Student

router = APIRouter()


@router.post("/sessions/start", response_model=AttendanceSessionOut)
def start_attendance_session(
    data: AttendanceSessionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    return start_session(data.course_id, current_user.id, db)


@router.post("/sessions/{session_id}/end", response_model=AttendanceSessionOut)
def end_attendance_session(
    session_id: UUID,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    return end_session(session_id, db)


@router.post("/manual", response_model=AttendanceOut)
def manual_mark(
    data: ManualAttendanceCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    record = manual_attendance(data, db)
    return _enrich_attendance(record, db)


@router.get("/my")
def my_attendance(
    course_id: Optional[UUID] = None,
    from_date: Optional[date] = None,
    to_date: Optional[date] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    student = get_student_by_user_id(current_user.id, db)
    if not student:
        raise HTTPException(status_code=404, detail="Student profile not found")
    records = get_student_attendance(student.id, course_id, from_date, to_date, db)
    return [_enrich_attendance(r, db) for r in records]


@router.get("/my/percentage")
def my_attendance_percentage(
    course_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    student = get_student_by_user_id(current_user.id, db)
    if not student:
        raise HTTPException(status_code=404, detail="Student profile not found")
    pct = get_course_attendance_percentage(student.id, course_id, db)
    return {"percentage": pct, "course_id": str(course_id)}


@router.get("/")
def all_attendance(
    course_id: Optional[UUID] = None,
    student_id: Optional[UUID] = None,
    from_date: Optional[date] = None,
    to_date: Optional[date] = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    query = db.query(Attendance)
    if course_id:
        query = query.filter(Attendance.course_id == course_id)
    if student_id:
        query = query.filter(Attendance.student_id == student_id)
    if from_date:
        query = query.filter(Attendance.date >= from_date)
    if to_date:
        query = query.filter(Attendance.date <= to_date)
    records = query.order_by(Attendance.date.desc()).limit(500).all()
    return [_enrich_attendance(r, db) for r in records]


@router.get("/low-attendance")
def low_attendance_students(
    threshold: float = 75.0,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    from sqlalchemy import func, and_
    from app.models.attendance import AttendanceStatus

    students = db.query(Student).all()
    result = []
    for student in students:
        total = db.query(func.count(Attendance.id)).filter(
            Attendance.student_id == student.id
        ).scalar() or 0
        if total == 0:
            continue
        present = db.query(func.count(Attendance.id)).filter(
            and_(
                Attendance.student_id == student.id,
                Attendance.status == AttendanceStatus.present,
            )
        ).scalar() or 0
        pct = round((present / total) * 100, 2)
        if pct < threshold:
            result.append({
                "student_id": str(student.id),
                "full_name": student.full_name,
                "roll_number": student.roll_number,
                "photo_url": student.photo_url,
                "attendance_percentage": pct,
                "present": present,
                "total": total,
            })
    return sorted(result, key=lambda x: x["attendance_percentage"])


def _enrich_attendance(record: Attendance, db: Session) -> dict:
    student = db.query(Student).filter(Student.id == record.student_id).first()
    return {
        "id": str(record.id),
        "student_id": str(record.student_id),
        "course_id": str(record.course_id),
        "session_id": str(record.session_id),
        "date": str(record.date),
        "status": record.status,
        "dress_compliant": record.dress_compliant,
        "confidence_score": record.confidence_score,
        "marked_by": record.marked_by,
        "marked_at": str(record.marked_at),
        "student_name": student.full_name if student else None,
        "roll_number": student.roll_number if student else None,
    }
