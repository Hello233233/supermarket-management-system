"""Authentication routes."""

from __future__ import annotations

from flask import Blueprint, flash, g, jsonify, redirect, render_template, request, url_for

from app.services.auth_service import AuthService
from app.utils.db import get_session
from app.utils.errors import AuthenticationError
from app.utils.forms import LoginForm
from app.utils.security import login_staff, logout_staff

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    form = LoginForm()
    if request.method == "GET":
        return render_template("auth/login.html", form=form, page_title="Staff Login")

    payload = request.get_json(silent=True) if request.is_json else request.form
    service = AuthService(get_session())
    try:
        staff = service.authenticate(
            account=str(payload.get("account", "")),
            password=str(payload.get("password", "")),
            actor_ip=request.remote_addr,
        )
    except AuthenticationError as error:
        if request.is_json:
            return jsonify({"error": error.message}), 401
        flash(error.message, "danger")
        form.account.data = str(payload.get("account", ""))
        return render_template("auth/login.html", form=form, page_title="Staff Login"), 401

    login_staff(staff)
    if request.is_json:
        return jsonify(
            {
                "staffId": staff.staff_id,
                "staffName": staff.staff_name,
                "role": int(staff.staff_auth),
            }
        )
    flash("Signed in successfully.", "success")
    if int(staff.staff_auth) == 0:
        return redirect(url_for("staff.list_staff"))
    return redirect(url_for("dashboard"))


@auth_bp.post("/logout")
def logout():
    service = AuthService(get_session())
    service.logout(getattr(g, "current_staff", None))
    logout_staff()
    if request.is_json:
        return jsonify({"status": "ok"})
    flash("Signed out.", "info")
    return redirect(url_for("auth.login"))
