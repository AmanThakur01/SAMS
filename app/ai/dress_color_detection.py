"""
Dress code compliance detection using OpenCV HSV colour masking.
Only needs: opencv-contrib-python numpy
"""

import json
import numpy as np
import cv2
from typing import Optional, Tuple

COMPLIANCE_THRESHOLD = 0.30  # 30% of torso pixels must match registered colour


def check_dress_compliance(
    image_array: np.ndarray,
    face_location: Tuple[int, int, int, int],
    lower_hsv_json: str,
    upper_hsv_json: str,
    image_is_bgr: bool = True,
) -> Tuple[bool, float]:
    """
    Check dress compliance by analysing the torso region below the detected face.

    Args:
        image_array    : numpy array (BGR if from OpenCV, RGB if from PIL)
        face_location  : (top, right, bottom, left)
        lower_hsv_json : e.g. '[100,50,50]'
        upper_hsv_json : e.g. '[130,255,255]'
        image_is_bgr   : True when image came from OpenCV (default)

    Returns:
        (is_compliant, compliance_ratio)
    """
    top, right, bottom, left = face_location

    bgr = image_array if image_is_bgr else cv2.cvtColor(image_array, cv2.COLOR_RGB2BGR)

    face_h = bottom - top
    t_top    = bottom
    t_bottom = min(bgr.shape[0], bottom + face_h * 2)
    t_left   = max(0, left)
    t_right  = min(bgr.shape[1], right)

    if t_bottom <= t_top or t_right <= t_left:
        return False, 0.0

    torso = bgr[t_top:t_bottom, t_left:t_right]
    if torso.size == 0:
        return False, 0.0

    try:
        lower = np.array(json.loads(lower_hsv_json), dtype=np.uint8)
        upper = np.array(json.loads(upper_hsv_json), dtype=np.uint8)
    except Exception:
        return False, 0.0

    hsv = cv2.cvtColor(torso, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv, lower, upper)

    total = mask.shape[0] * mask.shape[1]
    if total == 0:
        return False, 0.0

    ratio = int(np.count_nonzero(mask)) / total
    return ratio >= COMPLIANCE_THRESHOLD, ratio


def get_dominant_color_hsv(
    image_array: np.ndarray,
    image_is_bgr: bool = True,
) -> Optional[Tuple[list, list, str]]:
    """
    Find dominant colour using KMeans. Returns (lower_hsv, upper_hsv, name).
    Used by the colour-picker helper in student registration.
    """
    try:
        from sklearn.cluster import KMeans

        bgr = image_array if image_is_bgr else cv2.cvtColor(image_array, cv2.COLOR_RGB2BGR)
        hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
        pixels = hsv.reshape(-1, 3).astype(np.float32)

        km = KMeans(n_clusters=3, random_state=42, n_init=10)
        km.fit(pixels)
        unique, counts = np.unique(km.labels_, return_counts=True)
        dom = km.cluster_centers_[unique[np.argmax(counts)]]
        h, s, v = int(dom[0]), int(dom[1]), int(dom[2])

        lower = [max(0,   h - 15), max(0,   s - 50), max(0,   v - 50)]
        upper = [min(180, h + 15), min(255, s + 50), min(255, v + 50)]
        return lower, upper, _hsv_name(h, s, v)
    except Exception:
        return None


def _hsv_name(h: int, s: int, v: int) -> str:
    if s < 30:
        if v < 50:   return "Black"
        if v > 200:  return "White"
        return "Gray"
    if h < 10 or h > 170: return "Red"
    if h < 25:  return "Orange"
    if h < 35:  return "Yellow"
    if h < 85:  return "Green"
    if h < 100: return "Cyan"
    if h < 130: return "Blue"
    if h < 150: return "Indigo"
    return "Violet"
