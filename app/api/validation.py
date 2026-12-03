"""Input validation for user data sent to the API."""

from email_validator import EmailNotValidError, validate_email
from sqlalchemy import select

from app.extensions import db
from app.models import User

REQUIRED_FOR_NEW_USER = ("username", "email", "password")


def clean_body(data, limit):
    """Return the stripped `body` of a JSON object if it is 1..limit characters long, else None."""
    body = data.get("body") if isinstance(data, dict) else None
    if isinstance(body, str) and 0 < len(body.strip()) <= limit:
        return body.strip()
    return None


def body_error(limit):
    return f"body must be a string of 1 to {limit} characters"


def is_taken(column, value, user):
    existing = db.session.scalar(select(User).where(column == value))
    return existing is not None and existing != user


def check_username(value, user):
    if not isinstance(value, str) or not 0 < len(value) <= 64:
        return "username must be a string of 1 to 64 characters"
    if is_taken(User.username, value, user):
        return "please use a different username"
    return None


def check_email(value, user):
    try:
        value = validate_email(value, check_deliverability=False).normalized.lower()
    except (EmailNotValidError, TypeError, AttributeError):
        return "please use a valid email address"
    if len(value) > 120 or is_taken(User.email, value, user):
        return "please use a different email address"
    return None


def check_password(value, _user):
    if not isinstance(value, str) or not 8 <= len(value) <= 128:
        return "password must be a string of 8 to 128 characters"
    return None


def check_about_me(value, _user):
    if value is not None and (not isinstance(value, str) or len(value) > 140):
        return "about_me must be a string of at most 140 characters"
    return None


FIELD_CHECKS = {
    "username": check_username,
    "email": check_email,
    "password": check_password,
    "about_me": check_about_me,
}


def validate_user_data(data, user=None):
    """Return an error message for invalid input, or None when it is fine."""
    if not isinstance(data, dict):
        return "request body must be a JSON object"
    if user is None:
        missing = [name for name in REQUIRED_FOR_NEW_USER if name not in data]
        if missing:
            return "must include " + ", ".join(REQUIRED_FOR_NEW_USER) + " fields"
    for name, check in FIELD_CHECKS.items():
        if name in data and (error := check(data[name], user)):
            return error
    return None


def apply_user_data(user, data):
    for name in ("username", "about_me"):
        if name in data:
            setattr(user, name, data[name])
    if "email" in data:
        user.email = data["email"].strip().lower()
    if "password" in data:
        user.set_password(data["password"])
