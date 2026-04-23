"""Contextual help routes."""

from __future__ import annotations

from flask import Blueprint, g, jsonify, render_template, request

from app.policies.rbac import login_required
from app.services.help_service import HelpService
from app.utils.db import get_session

help_bp = Blueprint("help", __name__)


@help_bp.app_context_processor
def inject_current_help_module() -> dict[str, str]:
    if getattr(g, "current_staff", None) is None:
        return {}
    module_name = HelpService.resolve_module_name(request.endpoint)
    if module_name is None:
        return {}
    return {"current_help_module": module_name}


@help_bp.get("/api/help/<module_name>")
@login_required
def module_help(module_name: str):
    payload = HelpService(get_session()).get_help(module_name, role=g.current_staff.role)
    payload["panelHtml"] = render_template("help/panel.html", help_data=payload)
    return jsonify(payload)
