from fastapi import APIRouter, Depends, BackgroundTasks
from sqlalchemy.orm import Session
from typing import List
from uuid import UUID

from app.database import get_db
from app.middleware.auth_middleware import get_current_user, require_admin
from app.models.user import User
from app.models.course import Course
from app.schemas.payment import PaymentOrderCreate, PaymentOrderOut, PaymentVerify, PaymentOut, ManualPaymentMark
from app.services.payment_service import (
    create_payment_order, verify_payment,
    get_student_payments, get_all_payments, mark_manual_payment,
    send_fee_reminder_for_student,
)
from app.services.student_service import get_student_by_user_id
from app.services.email_service import send_fee_receipt

router = APIRouter()


@router.post("/create-order")
def create_order(
    data: PaymentOrderCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    student = get_student_by_user_id(current_user.id, db)
    if not student:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Student profile not found")
    return create_payment_order(student.id, data, db)


@router.post("/verify")
def verify_payment_endpoint(
    data: PaymentVerify,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    payment = verify_payment(data, db)

    # Send receipt email
    student = payment.student
    course = payment.course
    if student and course and student.user:
        background_tasks.add_task(
            send_fee_receipt,
            student_email=student.user.email,
            student_name=student.full_name,
            course_name=course.name,
            amount=str(payment.amount),
            payment_id=str(payment.id),
            paid_at=str(payment.paid_at),
        )

    return {
        "message": "Payment verified successfully",
        "payment_id": str(payment.id),
        "status": payment.status,
    }


@router.get("/my")
def my_payments(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    student = get_student_by_user_id(current_user.id, db)
    if not student:
        return []
    payments = get_student_payments(student.id, db)
    return [_enrich_payment(p, db) for p in payments]


@router.get("/all")
def all_payments(
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    payments = get_all_payments(db)
    return [_enrich_payment(p, db) for p in payments]


@router.post("/manual-mark")
def manual_mark_payment(
    data: ManualPaymentMark,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    payment = mark_manual_payment(data, db)
    return {"message": "Payment marked as paid", "payment_id": str(payment.id)}


@router.post("/send-reminder/{student_id}/{course_id}")
def send_reminder(
    student_id: UUID,
    course_id: UUID,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    send_fee_reminder_for_student(student_id, course_id, db)
    return {"message": "Fee reminder sent"}


def _enrich_payment(payment, db: Session) -> dict:
    course = db.query(Course).filter(Course.id == payment.course_id).first()
    return {
        "id": str(payment.id),
        "student_id": str(payment.student_id),
        "course_id": str(payment.course_id),
        "amount": float(payment.amount),
        "status": payment.status,
        "razorpay_order_id": payment.razorpay_order_id,
        "razorpay_payment_id": payment.razorpay_payment_id,
        "paid_at": str(payment.paid_at) if payment.paid_at else None,
        "created_at": str(payment.created_at),
        "course_name": course.name if course else None,
    }
