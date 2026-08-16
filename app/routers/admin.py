from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func, and_, case
from datetime import date, timedelta

from app.database import get_db
from app.middleware.auth_middleware import require_admin
from app.models.user import User
from app.models.student import Student
from app.models.attendance import Attendance, AttendanceStatus
from app.models.attendance_session import AttendanceSession, SessionStatus
from app.models.leave import Leave, LeaveStatus
from app.models.payment import Payment, PaymentStatus
from app.models.enrollment import Enrollment, EnrollmentStatus

router = APIRouter()


@router.get("/dashboard")
def admin_dashboard(
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    today = date.today()
    month_start = today.replace(day=1)

    total_students = db.query(func.count(Student.id)).scalar() or 0

    # Today's attendance
    today_sessions = db.query(AttendanceSession).filter(
        AttendanceSession.date == today
    ).all()
    session_ids = [s.id for s in today_sessions]

    today_present = 0
    today_total = 0
    if session_ids:
        today_present = db.query(func.count(Attendance.id)).filter(
            and_(
                Attendance.session_id.in_(session_ids),
                Attendance.status == AttendanceStatus.present,
            )
        ).scalar() or 0
        today_total = db.query(func.count(Attendance.id)).filter(
            Attendance.session_id.in_(session_ids)
        ).scalar() or 0

    today_attendance_pct = round((today_present / today_total * 100) if today_total > 0 else 0, 1)

    pending_leaves = db.query(func.count(Leave.id)).filter(
        Leave.status == LeaveStatus.pending
    ).scalar() or 0

    fee_collected = db.query(func.sum(Payment.amount)).filter(
        and_(
            Payment.status == PaymentStatus.paid,
            Payment.paid_at >= month_start,
        )
    ).scalar() or 0

    active_sessions = db.query(func.count(AttendanceSession.id)).filter(
        AttendanceSession.status == SessionStatus.active
    ).scalar() or 0

    return {
        "total_students": total_students,
        "today_attendance_pct": today_attendance_pct,
        "today_present": today_present,
        "today_total": today_total,
        "pending_leaves": pending_leaves,
        "fee_collected_this_month": float(fee_collected),
        "active_sessions": active_sessions,
    }
