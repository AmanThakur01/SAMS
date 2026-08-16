from sqlalchemy.orm import Session
from typing import List, Optional
from uuid import UUID

from app.models.notification import Notification, NotificationType, RecipientType
from app.models.enrollment import Enrollment, EnrollmentStatus
from app.models.student import Student
from app.schemas.notification import NotificationCreate


def create_notification(data: NotificationCreate, created_by: UUID, db: Session) -> List[Notification]:
    """Create notification(s) and return them."""
    notifications = []

    if data.recipient_type == RecipientType.all:
        students = db.query(Student).all()
        for student in students:
            n = Notification(
                type=data.type,
                title=data.title,
                message=data.message,
                recipient_type=data.recipient_type,
                student_id=student.id,
                created_by=created_by,
            )
            db.add(n)
            notifications.append(n)

    elif data.recipient_type == RecipientType.course and data.course_id:
        enrollments = db.query(Enrollment).filter(
            Enrollment.course_id == data.course_id,
            Enrollment.status == EnrollmentStatus.approved,
        ).all()
        for enrollment in enrollments:
            n = Notification(
                type=data.type,
                title=data.title,
                message=data.message,
                recipient_type=data.recipient_type,
                course_id=data.course_id,
                student_id=enrollment.student_id,
                created_by=created_by,
            )
            db.add(n)
            notifications.append(n)

    elif data.recipient_type == RecipientType.individual and data.student_id:
        n = Notification(
            type=data.type,
            title=data.title,
            message=data.message,
            recipient_type=data.recipient_type,
            student_id=data.student_id,
            created_by=created_by,
        )
        db.add(n)
        notifications.append(n)

    db.commit()
    return notifications


def get_student_notifications(student_id: UUID, db: Session) -> List[Notification]:
    return db.query(Notification).filter(
        Notification.student_id == student_id
    ).order_by(Notification.created_at.desc()).limit(50).all()


def mark_read(notification_id: UUID, student_id: UUID, db: Session):
    n = db.query(Notification).filter(
        Notification.id == notification_id,
        Notification.student_id == student_id,
    ).first()
    if n:
        n.is_read = True
        db.commit()


def get_unread_count(student_id: UUID, db: Session) -> int:
    return db.query(Notification).filter(
        Notification.student_id == student_id,
        Notification.is_read == False,
    ).count()
