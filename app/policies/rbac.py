"""RBAC decorators and helpers."""

from __future__ import annotations

from functools import wraps

from flask import g, jsonify, redirect, request, session, url_for

from app.models.enums import StaffRole
from app.utils.errors import AuthorizationError


def _wants_json() -> bool:
    return request.path.startswith("/api/") or request.is_json


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("staff_id"):
            if _wants_json():
                return jsonify({"error": "Authentication is required."}), 401
            return redirect(url_for("auth.login"))
        return view(*args, **kwargs)

    return wrapped


def roles_required(*roles: StaffRole):
    allowed = {int(role) for role in roles}

    def decorator(view):
        @wraps(view)
        @login_required
        def wrapped(*args, **kwargs):
            current_staff = getattr(g, "current_staff", None)
            if current_staff is None or int(current_staff.staff_auth) not in allowed:
                raise AuthorizationError("You do not have permission to access this resource.")
            return view(*args, **kwargs)

        return wrapped

    return decorator
