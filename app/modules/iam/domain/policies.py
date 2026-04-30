from __future__ import annotations

import re


def validate_password_strength(password: str) -> None:
    """Raise ValueError if the password does not meet minimum strength."""
    if len(password) < 8:
        raise ValueError("Password must be at least 8 characters")

    if not re.search(r"[A-Z]", password):
        raise ValueError("Password must contain at least one uppercase letter")

    if not re.search(r"\d", password):
        raise ValueError("Password must contain at least one digit")


def validate_email_format(email: str) -> None:
    """Raise ValueError if the email format is invalid."""
    pattern = r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$"
    if not re.match(pattern, email):
        raise ValueError("Invalid email format")


def normalize_email(email: str) -> str:
    return email.strip().lower()
