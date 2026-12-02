"""
FasalNet – Auth Helpers (JWT + password/input normalization wrappers)
"""
import re
from functools import wraps
from flask import jsonify
from flask_jwt_extended import get_jwt, verify_jwt_in_request
from werkzeug.security import check_password_hash


def normalize_phone(raw_phone) -> str:
    """
    Normalize phone input consistently across signup, OTP signup, login, and settings.
    - Trims whitespace and removes spaces, dashes, parentheses, and dots.
    - Strips Indian country code (+91 / 91 when 12 digits) or leading 0 (when 11 digits).
    - Preserves non-digit legacy values cleanly after stripping if not a standard phone.
    """
    if raw_phone is None:
        return ""
    s = str(raw_phone).strip()
    if not s:
        return ""
    # Remove common phone formatting separators
    cleaned = re.sub(r"[\s\-\(\)\.]+", "", s)
    if cleaned.startswith("+"):
        digits = cleaned[1:]
        if digits.isdigit():
            if digits.startswith("91") and len(digits) == 12:
                return digits[2:]
            return digits
    if cleaned.isdigit():
        if cleaned.startswith("91") and len(cleaned) == 12:
            return cleaned[2:]
        if cleaned.startswith("0") and len(cleaned) == 11:
            return cleaned[1:]
        return cleaned
    return s


def is_valid_10_digit_phone(phone: str) -> bool:
    """Return True if phone is strictly 10 ASCII digits."""
    return bool(phone and re.fullmatch(r"\d{10}", phone))


def normalize_email(raw_email) -> str | None:
    """Trim and lowercase email addresses consistently."""
    if raw_email is None:
        return None
    s = str(raw_email).strip().lower()
    return s or None


def safe_check_password(pw_hash: str | None, password: str | None) -> bool:
    """Safely verify password hash without crashing on null/malformed hashes."""
    if not pw_hash or not password or not isinstance(pw_hash, str):
        return False
    try:
        return check_password_hash(pw_hash, password)
    except (ValueError, TypeError):
        return False


def roles_required(*roles):
    """Decorator: allow only users whose role is in `roles`."""
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            verify_jwt_in_request()
            claims = get_jwt()
            if claims.get("role") not in roles:
                return jsonify({"error": "Insufficient permissions"}), 403
            return fn(*args, **kwargs)
        return wrapper
    return decorator
