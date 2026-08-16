import asyncio
from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect, HTTPException, BackgroundTasks
from sqlalchemy.orm import Session
from sqlalchemy import and_
from typing import List
from uuid import UUID
import json

from app.database import get_db, SessionLocal
from app.middleware.auth_middleware import get_current_user
from app.models.user import User
from app.models.enrollment import Enrollment, EnrollmentStatus
from app.models.student import Student
from app.models.attendance_session import AttendanceSession, SessionStatus
from app.ai.attendance_processor import get_or_create_session, get_session, process_frame
from app.services.attendance_service import record_ai_attendance
from app.services.email_service import send_dress_violation_alert, send_absence_alert
from app.utils.jwt_handler import decode_access_token

router = APIRouter()


def _get_enrolled_students(course_id: UUID, db: Session) -> List[dict]:
    """Fetch all approved enrolled students with their face encoding data."""
    enrollments = db.query(Enrollment).filter(
        Enrollment.course_id == course_id,
        Enrollment.status == EnrollmentStatus.approved,
    ).all()

    students = []
    for enrollment in enrollments:
        s = enrollment.student
        if s:
            students.append({
                "student_id": str(s.id),
                "full_name": s.full_name,
                "roll_number": s.roll_number,
                "photo_url": s.photo_url,
                "face_encoding": s.face_encoding,
                "dress_color_lower_hsv": s.dress_color_lower_hsv,
                "dress_color_upper_hsv": s.dress_color_upper_hsv,
                "dress_color_name": s.dress_color_name,
            })
    return students


@router.websocket("/ws/{session_id}")
async def attendance_websocket(
    websocket: WebSocket,
    session_id: str,
    token: str = None,
):
    """
    WebSocket endpoint for real-time frame processing.
    Admin sends base64 frames; server responds with attendance results.
    """
    await websocket.accept()

    # Authenticate via token query param
    if not token:
        await websocket.send_json({"error": "Authentication token required"})
        await websocket.close(code=1008)
        return

    payload = decode_access_token(token)
    if not payload or payload.get("role") != "admin":
        await websocket.send_json({"error": "Admin authentication required"})
        await websocket.close(code=1008)
        return

    db = SessionLocal()
    try:
        # Validate session
        session = db.query(AttendanceSession).filter(
            AttendanceSession.id == session_id,
            AttendanceSession.status == SessionStatus.active,
        ).first()

        if not session:
            await websocket.send_json({"error": "Active session not found"})
            await websocket.close(code=1008)
            return

        # Get session state and register websocket
        session_state = get_or_create_session(session_id, str(session.course_id))
        session_state.websocket_clients.append(websocket)

        # Load enrolled students
        enrolled_students = _get_enrolled_students(session.course_id, db)
        await websocket.send_json({
            "type": "session_started",
            "session_id": session_id,
            "enrolled_count": len(enrolled_students),
            "message": f"Session active with {len(enrolled_students)} enrolled students",
        })

        while True:
            try:
                data = await asyncio.wait_for(websocket.receive_text(), timeout=30.0)
                message = json.loads(data)

                if message.get("type") == "frame":
                    frame_base64 = message.get("frame")
                    if not frame_base64:
                        continue

                    # Process frame in thread pool to avoid blocking
                    loop = asyncio.get_event_loop()
                    results = await loop.run_in_executor(
                        None,
                        process_frame,
                        frame_base64,
                        enrolled_students,
                        session_state,
                    )

                    for result in results:
                        if result.student_id:
                            # Save to DB
                            try:
                                record_ai_attendance(
                                    student_id=result.student_id,
                                    course_id=session.course_id,
                                    session_id=session.id,
                                    confidence_score=result.confidence_score,
                                    dress_compliant=result.dress_compliant,
                                    db=db,
                                )
                            except Exception as e:
                                print(f"DB save error: {e}")

                            # Send dress violation alert in background
                            if result.dress_compliant is False:
                                asyncio.create_task(
                                    _send_dress_violation_bg(
                                        str(result.student_id),
                                        str(session.course_id),
                                        str(session.date),
                                        db,
                                    )
                                )

                        # Broadcast result
                        result_dict = {
                            "type": "attendance_result",
                            "student_id": str(result.student_id) if result.student_id else None,
                            "student_name": result.student_name,
                            "roll_number": result.roll_number,
                            "photo_url": result.photo_url,
                            "confidence_score": round(result.confidence_score, 3),
                            "status": result.status.value,
                            "dress_compliant": result.dress_compliant,
                            "dress_color_name": result.dress_color_name,
                            "message": result.message,
                        }
                        await websocket.send_json(result_dict)

                elif message.get("type") == "ping":
                    await websocket.send_json({"type": "pong"})

            except asyncio.TimeoutError:
                await websocket.send_json({"type": "keepalive"})

    except WebSocketDisconnect:
        pass
    except Exception as e:
        try:
            await websocket.send_json({"error": str(e)})
        except Exception:
            pass
    finally:
        if session_state and websocket in session_state.websocket_clients:
            session_state.websocket_clients.remove(websocket)
        db.close()


async def _send_dress_violation_bg(student_id: str, course_id: str, date_str: str, db: Session):
    """Send dress violation email to parents asynchronously."""
    try:
        from app.models.student import Student
        from app.models.course import Course
        student = db.query(Student).filter(Student.id == student_id).first()
        course = db.query(Course).filter(Course.id == course_id).first()
        if student and course and student.parent:
            parent_emails = []
            if student.parent.father_email:
                parent_emails.append(student.parent.father_email)
            if student.parent.mother_email:
                parent_emails.append(student.parent.mother_email)
            parent_name = student.parent.father_name or student.parent.mother_name or "Parent"
            if parent_emails:
                send_dress_violation_alert(
                    parent_emails=parent_emails,
                    parent_name=parent_name,
                    student_name=student.full_name,
                    date=date_str,
                    course_name=course.name,
                    expected_dress=student.dress_color_name or "Uniform",
                )
    except Exception as e:
        print(f"Dress violation email error: {e}")


@router.get("/sessions/{session_id}/results")
def get_session_results(
    session_id: str,
    _: User = Depends(get_current_user),
):
    """Get in-memory results for an active session."""
    session_state = get_session(session_id)
    if not session_state:
        raise HTTPException(status_code=404, detail="Session not found or not active")
    return {
        "session_id": session_id,
        "marked_count": len(session_state.marked_student_ids),
        "results": session_state.results,
    }


@router.post("/process-frame")
async def process_single_frame(
    payload: dict,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    """Process a single frame without WebSocket (for testing)."""
    session_id = payload.get("session_id")
    frame_base64 = payload.get("frame")
    course_id = payload.get("course_id")

    if not all([session_id, frame_base64, course_id]):
        raise HTTPException(status_code=400, detail="session_id, frame, and course_id are required")

    session_state = get_or_create_session(session_id, course_id)
    enrolled_students = _get_enrolled_students(UUID(course_id), db)

    loop = asyncio.get_event_loop()
    results = await loop.run_in_executor(
        None, process_frame, frame_base64, enrolled_students, session_state
    )

    for result in results:
        if result.student_id:
            record_ai_attendance(
                student_id=result.student_id,
                course_id=UUID(course_id),
                session_id=UUID(session_id),
                confidence_score=result.confidence_score,
                dress_compliant=result.dress_compliant,
                db=db,
            )

    return [r.dict() for r in results]
