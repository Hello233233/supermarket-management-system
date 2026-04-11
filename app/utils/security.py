"""Security helpers for password hashing and session management."""

from flask import session
from werkzeug.security import check_password_hash, generate_password_hash

from app.models.staff import Staff

SESSION_STAFF_ID_KEY = "staff_id"
SESSION_STAFF_ROLE_KEY = "staff_role"


def hash_password(raw_password: str) -> str:
    return generate_password_hash(raw_password)


def verify_password(raw_password: str, password_hash: str) -> bool:
    return check_password_hash(password_hash, raw_password)


def login_staff(staff: Staff) -> None:
    session.clear()
    session[SESSION_STAFF_ID_KEY] = staff.staff_id
    session[SESSION_STAFF_ROLE_KEY] = int(staff.staff_auth)


def logout_staff() -> None:
    session.clear()


def get_authenticated_staff_id() -> str | None:
    return session.get(SESSION_STAFF_ID_KEY)
