from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.orm import Session
from typing import List
from uuid import UUID

from app.database import get_db
from app.middleware.auth_middleware import get_current_user, require_admin
from app.models.user import User
from app.schemas.leave import LeaveCreate, LeaveDecision, LeaveOut
from app.services.leave_service import (
    apply_leave, decide_leave, get_student_leaves,
    get_pending_leaves, get_all_leaves,
)
from app.services.student_service import get_student_by_user_id
from app.services.email_service import send_leave_status_email

router = APIRouter()


@router.post("/apply", response_model=LeaveOut)
def apply_for_leave(
    data: LeaveCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    student = get_student_by_user_id(current_user.id, db)
    if not student:
        raise HTTPException(status_code=404, detail="Student profile not found")
    leave = apply_leave(student.id, data, db)
    return _enrich_leave(leave, db)


@router.get("/my", response_model=List[LeaveOut])
def my_leaves(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    student = get_student_by_user_id(current_user.id, db)
    if not student:
        raise HTTPException(status_code=404, detail="Student profile not found")
    leaves = get_student_leaves(student.id, db)
    return [_enrich_leave(l, db) for l in leaves]


@router.get("/pending")
def pending_leaves(
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    leaves = get_pending_leaves(db)
    return [_enrich_leave(l, db) for l in leaves]


@router.get("/all")
def all_leaves(
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    leaves = get_all_leaves(db)
    return [_enrich_leave(l, db) for l in leaves]


@router.put("/{leave_id}/decide")
def decide_leave_endpoint(
    leave_id: UUID,
    data: LeaveDecision,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    leave = decide_leave(leave_id, data, current_user.id, db)

    # Send email notification
    student = leave.student
    if student and student.user:
        background_tasks.add_task(
            send_leave_status_email,
            student_email=student.user.email,
            student_name=student.full_name,
            from_date=str(leave.from_date),
            to_date=str(leave.to_date),
            status=leave.status.value,
            admin_remark=leave.admin_remark,
        )

    return _enrich_leave(leave, db)


def _enrich_leave(leave, db: Session) -> dict:
    student = leave.student
    return {
        "id": str(leave.id),
        "student_id": str(leave.student_id),
        "from_date": str(leave.from_date),
        "to_date": str(leave.to_date),
        "reason": leave.reason,
        "document_url": leave.document_url,
        "status": leave.status,
        "admin_remark": leave.admin_remark,
        "applied_at": str(leave.applied_at),
        "decided_at": str(leave.decided_at) if leave.decided_at else None,
        "student_name": student.full_name if student else None,
        "roll_number": student.roll_number if student else None,
    }
