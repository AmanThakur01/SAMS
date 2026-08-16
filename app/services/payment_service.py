import hmac
import hashlib
from sqlalchemy.orm import Session
from fastapi import HTTPException
from typing import List
from uuid import UUID
from datetime import datetime

from app.models.payment import Payment, PaymentStatus
from app.models.course import Course
from app.models.student import Student
from app.config import settings
from app.schemas.payment import PaymentOrderCreate, PaymentVerify, ManualPaymentMark


def _get_razorpay_client():
    """
    Lazy-load razorpay so a missing pkg_resources doesn't crash the whole app.
    Install fix: pip install setuptools && pip install razorpay --upgrade
    """
    try:
        import razorpay
        return razorpay.Client(auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET))
    except ModuleNotFoundError as e:
        raise HTTPException(
            status_code=500,
            detail=f"Razorpay not available: {e}. Run: pip install setuptools razorpay --upgrade"
        )


def create_payment_order(student_id: UUID, data: PaymentOrderCreate, db: Session) -> dict:
    course = db.query(Course).filter(Course.id == data.course_id, Course.is_active == True).first()
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")

    if db.query(Payment).filter(
        Payment.student_id == student_id,
        Payment.course_id == data.course_id,
        Payment.status == PaymentStatus.paid,
    ).first():
        raise HTTPException(status_code=400, detail="Fee already paid for this course")

    amount_paise = int(float(course.fee_amount) * 100)

    client = _get_razorpay_client()
    try:
        order = client.order.create({
            "amount": amount_paise,
            "currency": "INR",
            "receipt": f"sams_{student_id}",
        })
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Razorpay order creation failed: {e}")

    payment = Payment(
        student_id=student_id,
        course_id=data.course_id,
        amount=course.fee_amount,
        status=PaymentStatus.pending,
        razorpay_order_id=order["id"],
    )
    db.add(payment)
    db.commit()
    db.refresh(payment)

    return {
        "payment_id": str(payment.id),
        "razorpay_order_id": order["id"],
        "amount": amount_paise,
        "currency": "INR",
        "course_name": course.name,
    }


def verify_payment(data: PaymentVerify, db: Session) -> Payment:
    payment = db.query(Payment).filter(
        Payment.razorpay_order_id == data.razorpay_order_id
    ).first()
    if not payment:
        raise HTTPException(status_code=404, detail="Payment not found")

    msg = f"{data.razorpay_order_id}|{data.razorpay_payment_id}"
    expected = hmac.new(
        settings.RAZORPAY_KEY_SECRET.encode("utf-8"),
        msg.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()

    if not hmac.compare_digest(expected, data.razorpay_signature):
        payment.status = PaymentStatus.failed
        db.commit()
        raise HTTPException(status_code=400, detail="Signature verification failed")

    payment.status = PaymentStatus.paid
    payment.razorpay_payment_id = data.razorpay_payment_id
    payment.razorpay_signature = data.razorpay_signature
    payment.paid_at = datetime.utcnow()
    db.commit()
    db.refresh(payment)
    return payment


def get_student_payments(student_id: UUID, db: Session) -> List[Payment]:
    return db.query(Payment).filter(
        Payment.student_id == student_id
    ).order_by(Payment.created_at.desc()).all()


def get_all_payments(db: Session) -> List[Payment]:
    return db.query(Payment).order_by(Payment.created_at.desc()).all()


def mark_manual_payment(data: ManualPaymentMark, db: Session) -> Payment:
    payment = Payment(
        student_id=data.student_id,
        course_id=data.course_id,
        amount=data.amount,
        status=PaymentStatus.paid,
        paid_at=datetime.utcnow(),
    )
    db.add(payment)
    db.commit()
    db.refresh(payment)
    return payment


def send_fee_reminder_for_student(student_id: UUID, course_id: UUID, db: Session):
    from app.services.email_service import send_fee_reminder
    student = db.query(Student).filter(Student.id == student_id).first()
    course = db.query(Course).filter(Course.id == course_id).first()
    if not student or not course:
        raise HTTPException(status_code=404, detail="Student or course not found")

    parent_emails = []
    parent_name = "Parent/Guardian"
    if student.parent:
        if student.parent.father_email:
            parent_emails.append(student.parent.father_email)
        if student.parent.mother_email:
            parent_emails.append(student.parent.mother_email)
        parent_name = student.parent.father_name or student.parent.mother_name or parent_name

    if parent_emails:
        send_fee_reminder(
            parent_emails=parent_emails,
            parent_name=parent_name,
            student_name=student.full_name,
            course_name=course.name,
            amount=str(course.fee_amount),
            due_date="Immediately",
        )
