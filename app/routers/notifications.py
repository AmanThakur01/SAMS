from fastapi import APIRouter, Depends, BackgroundTasks
from sqlalchemy.orm import Session
from uuid import UUID
from typing import List

from app.database import get_db, SessionLocal
from app.middleware.auth_middleware import get_current_user, require_admin
from app.models.user import User
from app.models.student import Student
from app.models.enrollment import Enrollment, EnrollmentStatus
from app.schemas.notification import NotificationCreate, NotificationOut
from app.services.notification_service import (
    create_notification, get_student_notifications,
    mark_read, get_unread_count,
)
from app.services.student_service import get_student_by_user_id
from app.services.email_service import send_holiday_notice

router = APIRouter()


def _send_emails_background(data_dict: dict):
    """
    Send emails to all relevant students and parents.
    Opens its own DB session because background tasks run after
    the request session is already closed.
    """
    db = SessionLocal()
    try:
        recipient_type = data_dict["recipient_type"]
        course_id      = data_dict.get("course_id")
        student_id     = data_dict.get("student_id")
        title          = data_dict["title"]
        message        = data_dict["message"]

        recipients: List[Student] = []

        if recipient_type == "all":
            recipients = db.query(Student).all()
            print(f"[Notification] Sending to ALL students ({len(recipients)} found)")

        elif recipient_type == "course" and course_id:
            enrollments = db.query(Enrollment).filter(
                Enrollment.course_id == course_id,
                Enrollment.status == EnrollmentStatus.approved,
            ).all()
            recipients = [e.student for e in enrollments if e.student]
            print(f"[Notification] Sending to course {course_id} ({len(recipients)} students)")

        elif recipient_type == "individual" and student_id:
            student = db.query(Student).filter(Student.id == student_id).first()
            if student:
                recipients = [student]
            print(f"[Notification] Sending to individual student {student_id}")

        if not recipients:
            print("[Notification] No recipients found — no emails sent")
            return

        sent = 0
        failed = 0
        for student in recipients:
            if not student or not student.user:
                continue

            # Collect all email addresses for this student
            emails = [student.user.email]
            if student.parent:
                if student.parent.father_email:
                    emails.append(student.parent.father_email)
                if student.parent.mother_email:
                    emails.append(student.parent.mother_email)

            # Remove duplicates and empty strings
            emails = list({e for e in emails if e and e.strip()})

            print(f"[Notification] Emailing {student.full_name} → {emails}")

            result = send_holiday_notice(
                recipient_emails=emails,
                student_name=student.full_name,
                title=title,
                message=message,
                date="",
            )

            if result:
                sent += 1
            else:
                failed += 1

        print(f"[Notification] Email results: {sent} sent, {failed} failed")

    except Exception as e:
        import traceback
        print(f"[Notification] Background email error: {e}")
        traceback.print_exc()
    finally:
        db.close()


@router.post("/broadcast")
def broadcast(
    data: NotificationCreate,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    # Save to DB first
    notifications = create_notification(data, current_user.id, db)

    # Pass plain dict to background task — NOT the pydantic model
    # (pydantic models can't be pickled across threads safely)
    data_dict = {
        "recipient_type": data.recipient_type.value,
        "course_id": str(data.course_id) if data.course_id else None,
        "student_id": str(data.student_id) if data.student_id else None,
        "title": data.title,
        "message": data.message,
        "type": data.type.value,
    }
    background_tasks.add_task(_send_emails_background, data_dict)

    return {
        "message": f"Notification saved for {len(notifications)} recipient(s). Emails sending in background.",
        "count": len(notifications),
    }


@router.get("/my", response_model=List[NotificationOut])
def my_notifications(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    student = get_student_by_user_id(current_user.id, db)
    if not student:
        return []
    return get_student_notifications(student.id, db)


@router.get("/unread-count")
def unread_count(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    student = get_student_by_user_id(current_user.id, db)
    if not student:
        return {"count": 0}
    return {"count": get_unread_count(student.id, db)}


@router.put("/{notification_id}/read")
def mark_as_read(
    notification_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    student = get_student_by_user_id(current_user.id, db)
    if student:
        mark_read(notification_id, student.id, db)
    return {"message": "Marked as read"}
