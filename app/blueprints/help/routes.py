"""Contextual help routes."""

from __future__ import annotations

from flask import Blueprint, g, jsonify, render_template

from app.policies.rbac import login_required
from app.services.help_service import HelpService
from app.utils.db import get_session

help_bp = Blueprint("help", __name__)


@help_bp.get("/api/help/<module_name>")
@login_required
def module_help(module_name: str):
    payload = HelpService(get_session()).get_help(module_name, role=g.current_staff.role)
    payload["panelHtml"] = render_template("help/panel.html", help_data=payload)
    return jsonify(payload)
