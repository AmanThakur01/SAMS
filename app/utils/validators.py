import re
from typing import Optional


def validate_phone(phone: str) -> bool:
    pattern = r"^\+?[0-9]{7,15}$"
    return bool(re.match(pattern, phone))


def validate_hsv_range(hsv_str: str) -> bool:
    """Validate HSV range string like '[100,50,50]'."""
    try:
        import json
        values = json.loads(hsv_str)
        if len(values) != 3:
            return False
        h, s, v = values
        return 0 <= h <= 180 and 0 <= s <= 255 and 0 <= v <= 255
    except Exception:
        return False


def generate_roll_number(sequence: int) -> str:
    """Generate roll number like SAMS20240001."""
    from datetime import datetime
    year = datetime.utcnow().year
    return f"SAMS{year}{sequence:04d}"
