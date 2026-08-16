"""
Face recognition using ONLY OpenCV — no dlib, no face_recognition library.

Install: pip install opencv-contrib-python Pillow numpy
That's it. Nothing else needed.
"""

import cv2
import numpy as np
import base64
from io import BytesIO
from typing import Optional, List, Tuple
from PIL import Image

# ── Constants ─────────────────────────────────────────────────────────────────
FACE_SIZE = (128, 128)
CONFIDENCE_THRESHOLD = 70   # LBPH distance: 0=identical, >70=different person

# Haar cascade — bundled with every OpenCV install, no download needed
_cascade = cv2.CascadeClassifier(
    cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
)


# ── Helpers ───────────────────────────────────────────────────────────────────

def _b64_to_bgr(image_b64: str) -> Optional[np.ndarray]:
    """Decode base64 image string to BGR numpy array."""
    try:
        if "," in image_b64:
            image_b64 = image_b64.split(",", 1)[1]
        raw = base64.b64decode(image_b64)
        pil = Image.open(BytesIO(raw)).convert("RGB")
        return cv2.cvtColor(np.array(pil), cv2.COLOR_RGB2BGR)
    except Exception as e:
        print(f"[FaceRec] Image decode error: {e}")
        return None


def _detect(bgr: np.ndarray) -> List[Tuple[int, int, int, int]]:
    """Detect faces using Haar cascade. Returns list of (x,y,w,h), largest first."""
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    faces = _cascade.detectMultiScale(
        gray,
        scaleFactor=1.1,
        minNeighbors=5,
        minSize=(60, 60),
        flags=cv2.CASCADE_SCALE_IMAGE,
    )
    if len(faces) == 0:
        return []
    return sorted([tuple(f) for f in faces], key=lambda f: f[2] * f[3], reverse=True)


def _extract_roi(bgr: np.ndarray, x: int, y: int, w: int, h: int) -> np.ndarray:
    """Crop face, convert to grayscale, resize and equalise histogram."""
    roi = bgr[y:y + h, x:x + w]
    gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
    resized = cv2.resize(gray, FACE_SIZE, interpolation=cv2.INTER_AREA)
    return cv2.equalizeHist(resized)


def _roi_to_b64(roi: np.ndarray) -> str:
    """Encode grayscale face array to base64 PNG for DB storage."""
    pil = Image.fromarray(roi)
    buf = BytesIO()
    pil.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("utf-8")


def _b64_to_roi(b64: str) -> Optional[np.ndarray]:
    """Decode stored base64 PNG back to grayscale numpy array."""
    try:
        raw = base64.b64decode(b64)
        pil = Image.open(BytesIO(raw)).convert("L")
        return np.array(pil)
    except Exception:
        return None


# ── Public API ────────────────────────────────────────────────────────────────

def encode_face_from_base64(image_b64: str) -> Optional[str]:
    """
    REGISTRATION: detect face in photo and return base64 PNG string for DB storage.
    Returns None if no face detected.
    """
    bgr = _b64_to_bgr(image_b64)
    if bgr is None:
        return None
    faces = _detect(bgr)
    if not faces:
        print("[FaceRec] No face detected in registration photo")
        return None
    x, y, w, h = faces[0]
    roi = _extract_roi(bgr, x, y, w, h)
    return _roi_to_b64(roi)


def decode_face_encoding(encoding_str: str) -> Optional[np.ndarray]:
    """Load stored face encoding (base64 PNG) back to numpy array."""
    if not encoding_str:
        return None
    return _b64_to_roi(encoding_str)


def detect_faces_in_frame(
    frame_b64: str,
) -> Tuple[np.ndarray, List[Tuple[int, int, int, int]], List[np.ndarray]]:
    """
    ATTENDANCE: detect all faces in a webcam frame.

    Returns:
        bgr_image     : full frame as BGR numpy array
        face_locations: list of (x, y, w, h) tuples
        face_regions  : preprocessed grayscale arrays ready for LBPH comparison
    """
    bgr = _b64_to_bgr(frame_b64)
    if bgr is None:
        return np.array([]), [], []

    locations = _detect(bgr)
    regions = [_extract_roi(bgr, x, y, w, h) for (x, y, w, h) in locations]
    return bgr, locations, regions
