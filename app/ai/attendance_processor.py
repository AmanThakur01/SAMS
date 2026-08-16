"""
Attendance processor using OpenCV LBPH face recognition.
Zero external AI dependencies — only opencv-contrib-python + numpy.
"""

import cv2
import numpy as np
from typing import Dict, List, Optional, Set
from uuid import UUID

from app.ai.face_recognition_service import (
    detect_faces_in_frame,
    decode_face_encoding,
    CONFIDENCE_THRESHOLD,
)
from app.ai.dress_color_detection import check_dress_compliance
from app.schemas.attendance import FrameProcessResult
from app.models.attendance import AttendanceStatus


# ── Session State ──────────────────────────────────────────────────────────────

class SessionState:
    def __init__(self, session_id: str, course_id: str):
        self.session_id = session_id
        self.course_id = course_id
        self.marked_student_ids: Set[str] = set()
        self.results: List[dict] = []
        self.websocket_clients: list = []

    def already_marked(self, student_id: str) -> bool:
        return student_id in self.marked_student_ids

    def mark_student(self, student_id: str, result: dict):
        self.marked_student_ids.add(student_id)
        self.results.append(result)

    async def broadcast(self, message: dict):
        dead = []
        for ws in self.websocket_clients:
            try:
                await ws.send_json(message)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.websocket_clients.remove(ws)


# ── Global Session Registry ────────────────────────────────────────────────────

_active_sessions: Dict[str, SessionState] = {}


def get_or_create_session(session_id: str, course_id: str) -> SessionState:
    if session_id not in _active_sessions:
        _active_sessions[session_id] = SessionState(session_id, course_id)
    return _active_sessions[session_id]


def get_session(session_id: str) -> Optional[SessionState]:
    return _active_sessions.get(session_id)


def close_session(session_id: str):
    _active_sessions.pop(session_id, None)


# ── Core Processing ────────────────────────────────────────────────────────────

def process_frame(
    frame_b64: str,
    enrolled_students: List[dict],
    session_state: SessionState,
) -> List[FrameProcessResult]:
    """
    Process one webcam frame with OpenCV LBPH face recognition.

    Each enrolled_student dict needs:
        student_id, full_name, roll_number, photo_url,
        face_encoding (base64 PNG string from DB),
        dress_color_lower_hsv, dress_color_upper_hsv, dress_color_name
    """

    # ── Step 1: Detect faces in frame ──
    try:
        bgr_image, face_locations, face_regions = detect_faces_in_frame(frame_b64)
    except Exception as e:
        return [_unknown_result(f"Frame error: {e}")]

    if not face_regions:
        return []  # No faces visible — normal, just keep scanning

    # ── Step 2: Build known-face arrays from enrolled students ──
    known_arrays: List[np.ndarray] = []
    valid_students: List[dict] = []

    for s in enrolled_students:
        if not s.get("face_encoding"):
            continue
        arr = decode_face_encoding(s["face_encoding"])
        if arr is not None:
            known_arrays.append(arr)
            valid_students.append(s)

    if not known_arrays:
        return [_unknown_result("No students have face data registered yet")]

    # ── Step 3: Train LBPH recognizer on all enrolled faces ──
    recognizer = cv2.face.LBPHFaceRecognizer_create(
        radius=1,
        neighbors=8,
        grid_x=8,
        grid_y=8,
        threshold=float(CONFIDENCE_THRESHOLD),
    )
    labels = np.array(range(len(known_arrays)), dtype=np.int32)
    recognizer.train(known_arrays, labels)

    # ── Step 4: Identify each detected face ──
    results: List[FrameProcessResult] = []

    for face_region, (x, y, w, h) in zip(face_regions, face_locations):
        predicted_label, distance = recognizer.predict(face_region)
        confidence = max(0.0, 1.0 - distance / 100.0)
        is_match = distance <= CONFIDENCE_THRESHOLD

        if not is_match:
            results.append(_unknown_result(
                f"Face not recognised (distance={distance:.1f})",
                confidence=confidence,
            ))
            continue

        matched = valid_students[predicted_label]
        student_id = matched["student_id"]

        if session_state.already_marked(student_id):
            continue  # Already counted this student today

        # ── Step 5: Dress compliance check ──
        dress_compliant: Optional[bool] = None
        if matched.get("dress_color_lower_hsv") and matched.get("dress_color_upper_hsv"):
            try:
                # Convert OpenCV (x,y,w,h) to (top,right,bottom,left)
                top, right, bottom, left = y, x + w, y + h, x
                is_compliant, _ = check_dress_compliance(
                    image_array=bgr_image,
                    face_location=(top, right, bottom, left),
                    lower_hsv_json=matched["dress_color_lower_hsv"],
                    upper_hsv_json=matched["dress_color_upper_hsv"],
                    image_is_bgr=True,
                )
                dress_compliant = is_compliant
            except Exception as e:
                print(f"[Dress] Check failed: {e}")

        result = FrameProcessResult(
            student_id=UUID(student_id),
            student_name=matched["full_name"],
            roll_number=matched["roll_number"],
            photo_url=matched.get("photo_url"),
            confidence_score=round(confidence, 3),
            status=AttendanceStatus.present,
            dress_compliant=dress_compliant,
            dress_color_name=matched.get("dress_color_name"),
            message="Attendance marked",
        )

        session_state.mark_student(student_id, result.model_dump(mode="json"))
        results.append(result)

    return results


def _unknown_result(message: str, confidence: float = 0.0) -> FrameProcessResult:
    return FrameProcessResult(
        student_id=None,
        student_name="Unknown",
        roll_number=None,
        photo_url=None,
        confidence_score=confidence,
        status=AttendanceStatus.absent,
        dress_compliant=None,
        dress_color_name=None,
        message=message,
    )
