from sqlalchemy.orm import Session
from fastapi import HTTPException
from typing import List, Optional
from uuid import UUID
from datetime import datetime

from app.models.leave import Leave, LeaveStatus
from app.models.student import Student
from app.schemas.leave import LeaveCreate, LeaveDecision


def apply_leave(student_id: UUID, data: LeaveCreate, db: Session) -> Leave:
    if data.to_date < data.from_date:
        raise HTTPException(status_code=400, detail="to_date must be after from_date")

    leave = Leave(
        student_id=student_id,
        from_date=data.from_date,
        to_date=data.to_date,
        reason=data.reason,
        document_url=data.document_url,
        status=LeaveStatus.pending,
    )
    db.add(leave)
    db.commit()
    db.refresh(leave)
    return leave


def decide_leave(leave_id: UUID, decision: LeaveDecision, admin_id: UUID, db: Session) -> Leave:
    leave = db.query(Leave).filter(Leave.id == leave_id).first()
    if not leave:
        raise HTTPException(status_code=404, detail="Leave not found")
    if leave.status != LeaveStatus.pending:
        raise HTTPException(status_code=400, detail="Leave already decided")

    leave.status = decision.status
    leave.admin_remark = decision.admin_remark
    leave.decided_by = admin_id
    leave.decided_at = datetime.utcnow()
    db.commit()
    db.refresh(leave)
    return leave


def get_student_leaves(student_id: UUID, db: Session) -> List[Leave]:
    return db.query(Leave).filter(Leave.student_id == student_id).order_by(Leave.applied_at.desc()).all()


def get_pending_leaves(db: Session) -> List[Leave]:
    return db.query(Leave).filter(Leave.status == LeaveStatus.pending).order_by(Leave.applied_at.asc()).all()


def get_all_leaves(db: Session) -> List[Leave]:
    return db.query(Leave).order_by(Leave.applied_at.desc()).all()
