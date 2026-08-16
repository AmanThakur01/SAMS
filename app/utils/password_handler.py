"""
Password hashing using bcrypt directly instead of passlib.
Fixes two Python 3.12 issues:
  1. AttributeError: module 'bcrypt' has no attribute '__about__'  (passlib+bcrypt version mismatch)
  2. ValueError: password cannot be longer than 72 bytes           (bcrypt limitation)

Solution: use bcrypt directly, and pre-hash long passwords with SHA-256
so we never exceed 72 bytes while still supporting any password length.
"""

import bcrypt
import hashlib
import base64


def _prepare(password: str) -> bytes:
    """
    SHA-256 hash the password first, then base64-encode it.
    Result is always exactly 44 bytes — well under bcrypt's 72-byte limit.
    This also means passwords longer than 72 chars work correctly.
    """
    digest = hashlib.sha256(password.encode("utf-8")).digest()
    return base64.b64encode(digest)


def hash_password(password: str) -> str:
    """Hash a password for storage."""
    prepared = _prepare(password)
    hashed = bcrypt.hashpw(prepared, bcrypt.gensalt(rounds=12))
    return hashed.decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plain password against a stored hash."""
    try:
        prepared = _prepare(plain_password)
        return bcrypt.checkpw(prepared, hashed_password.encode("utf-8"))
    except Exception:
        return False
