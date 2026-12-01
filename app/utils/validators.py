"""Input validation helpers for forms and service boundaries."""

import re
from typing import Optional

EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
PHONE_REGEX = re.compile(r"^[0-9+\-\s()]{7,18}$")


def validate_required(value: str, field_name: str) -> str:
    """Ensure a string value is non-empty after stripping whitespace."""
    cleaned = (value or "").strip()
    if not cleaned:
        raise ValueError(f"{field_name} is required.")
    return cleaned


def validate_email(email: str, required: bool = True) -> str:
    """Validate email format."""
    cleaned = (email or "").strip()
    if not cleaned:
        if required:
            raise ValueError("Email address is required.")
        return ""
    if not EMAIL_REGEX.match(cleaned):
        raise ValueError("Please enter a valid email address.")
    return cleaned


def validate_phone(phone: str, required: bool = True) -> str:
    """Validate phone number format."""
    cleaned = (phone or "").strip()
    if not cleaned:
        if required:
            raise ValueError("Phone number is required.")
        return ""
    digits = re.sub(r"\D", "", cleaned)
    if not PHONE_REGEX.match(cleaned) or len(digits) < 7 or len(digits) > 15:
        raise ValueError("Please enter a valid phone number (7-15 digits).")
    return cleaned


def validate_float_range(
    value: str, field_name: str, min_val: float, max_val: float
) -> float:
    """Parse and validate a float within [min_val, max_val]."""
    try:
        parsed = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field_name} must be a valid number.") from exc
    if parsed < min_val or parsed > max_val:
        raise ValueError(f"{field_name} must be between {min_val} and {max_val}.")
    return parsed


def validate_int_range(
    value: str, field_name: str, min_val: int, max_val: int
) -> int:
    """Parse and validate an integer within [min_val, max_val]."""
    try:
        parsed = int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field_name} must be a whole number.") from exc
    if parsed < min_val or parsed > max_val:
        raise ValueError(f"{field_name} must be between {min_val} and {max_val}.")
    return parsed


def safe_optional_str(value: Optional[str]) -> str:
    """Normalize an optional string."""
    return (value or "").strip()
