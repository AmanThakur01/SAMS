from sqlalchemy.orm import Session
from sqlalchemy import and_
from fastapi import HTTPException
from typing import List, Optional
from uuid import UUID
from datetime import date, datetime

from app.models.attendance import Attendance, AttendanceStatus, MarkedBy
from app.models.attendance_session import AttendanceSession, SessionStatus
from app.models.enrollment import Enrollment, EnrollmentStatus
from app.models.student import Student
from app.schemas.attendance import ManualAttendanceCreate


def start_session(course_id: UUID, admin_id: UUID, db: Session) -> AttendanceSession:
    # Check if session already active for this course today
    existing = db.query(AttendanceSession).filter(
        and_(
            AttendanceSession.course_id == course_id,
            AttendanceSession.date == date.today(),
            AttendanceSession.status == SessionStatus.active,
        )
    ).first()
    if existing:
        return existing

    session = AttendanceSession(
        course_id=course_id,
        admin_id=admin_id,
        date=date.today(),
        start_time=datetime.utcnow(),
        status=SessionStatus.active,
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    return session


def end_session(session_id: UUID, db: Session) -> AttendanceSession:
    session = db.query(AttendanceSession).filter(AttendanceSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    session.status = SessionStatus.completed
    session.end_time = datetime.utcnow()

    # Mark absent students who were not marked present
    enrolled = db.query(Enrollment).filter(
        and_(
            Enrollment.course_id == session.course_id,
            Enrollment.status == EnrollmentStatus.approved,
        )
    ).all()

    marked_ids = {
        a.student_id for a in db.query(Attendance).filter(
            Attendance.session_id == session_id
        ).all()
    }

    for enrollment in enrolled:
        if enrollment.student_id not in marked_ids:
            absent = Attendance(
                student_id=enrollment.student_id,
                course_id=session.course_id,
                session_id=session.id,
                date=session.date,
                status=AttendanceStatus.absent,
                marked_by=MarkedBy.ai,
                marked_at=datetime.utcnow(),
            )
            db.add(absent)

    db.commit()
    db.refresh(session)
    return session


def record_ai_attendance(
    student_id: UUID,
    course_id: UUID,
    session_id: UUID,
    confidence_score: float,
    dress_compliant: Optional[bool],
    db: Session,
) -> Attendance:
    # Prevent duplicate
    existing = db.query(Attendance).filter(
        and_(
            Attendance.student_id == student_id,
            Attendance.session_id == session_id,
        )
    ).first()
    if existing:
        return existing

    record = Attendance(
        student_id=student_id,
        course_id=course_id,
        session_id=session_id,
        date=date.today(),
        status=AttendanceStatus.present,
        dress_compliant=dress_compliant,
        confidence_score=confidence_score,
        marked_by=MarkedBy.ai,
        marked_at=datetime.utcnow(),
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def manual_attendance(data: ManualAttendanceCreate, db: Session) -> Attendance:
    existing = db.query(Attendance).filter(
        and_(
            Attendance.student_id == data.student_id,
            Attendance.session_id == data.session_id,
        )
    ).first()

    if existing:
        existing.status = data.status
        existing.marked_by = MarkedBy.manual
        if data.dress_compliant is not None:
            existing.dress_compliant = data.dress_compliant
        db.commit()
        db.refresh(existing)
        return existing

    session = db.query(AttendanceSession).filter(AttendanceSession.id == data.session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    record = Attendance(
        student_id=data.student_id,
        course_id=session.course_id,
        session_id=data.session_id,
        date=session.date,
        status=data.status,
        dress_compliant=data.dress_compliant,
        marked_by=MarkedBy.manual,
        marked_at=datetime.utcnow(),
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def get_student_attendance(
    student_id: UUID,
    course_id: Optional[UUID],
    from_date: Optional[date],
    to_date: Optional[date],
    db: Session,
) -> List[Attendance]:
    query = db.query(Attendance).filter(Attendance.student_id == student_id)
    if course_id:
        query = query.filter(Attendance.course_id == course_id)
    if from_date:
        query = query.filter(Attendance.date >= from_date)
    if to_date:
        query = query.filter(Attendance.date <= to_date)
    return query.order_by(Attendance.date.desc()).all()


def get_course_attendance_percentage(student_id: UUID, course_id: UUID, db: Session) -> float:
    total = db.query(Attendance).filter(
        Attendance.student_id == student_id,
        Attendance.course_id == course_id,
    ).count()
    if total == 0:
        return 0.0
    present = db.query(Attendance).filter(
        Attendance.student_id == student_id,
        Attendance.course_id == course_id,
        Attendance.status == AttendanceStatus.present,
    ).count()
    return round((present / total) * 100, 2)
