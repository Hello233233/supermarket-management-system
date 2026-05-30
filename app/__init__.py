"""Flask application factory and request lifecycle hooks."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from types import SimpleNamespace

from flask import Flask, g, jsonify, redirect, render_template, request, session, url_for
from sqlalchemy.exc import SQLAlchemyError

from app.blueprints.auth.routes import auth_bp
from app.blueprints.help.routes import help_bp
from app.blueprints.inventory.routes import inventory_bp
from app.blueprints.members.routes import members_bp
from app.blueprints.pos.routes import pos_bp
from app.blueprints.products.routes import products_bp
from app.blueprints.promotions.routes import promotions_bp
from app.blueprints.reports.routes import reports_bp
from app.blueprints.sales.routes import sales_bp
from app.blueprints.staff.routes import staff_bp
from app.blueprints.suppliers.routes import suppliers_bp
from app.blueprints.system.routes import system_bp
from app.models.enums import (
    BusinessStatus,
    EmploymentStatus,
    ProductStatus,
    PromotionType,
    RecordStatus,
    StaffRole,
)
from app.repositories.staff_repository import StaffRepository
from app.utils.db import close_session, get_session, init_db
from app.utils.errors import register_error_handlers
from app.utils.maintenance import get_maintenance_state, is_maintenance_mode_enabled
from app.utils.navigation import (
    build_dashboard_sections,
    build_navigation,
    get_dashboard_metrics,
    get_workspace,
    resolve_role,
)


def create_app(config_overrides: dict | None = None) -> Flask:
    """Create and configure the Flask application."""
    app = Flask(__name__)
    from app.config import get_config

    app.config.from_object(get_config())
    if config_overrides:
        app.config.update(config_overrides)

    Path(app.config["LOG_DIR"]).mkdir(parents=True, exist_ok=True)
    Path(app.config["EXPORT_DIR"]).mkdir(parents=True, exist_ok=True)

    init_db(app)
    register_error_handlers(app)

    def _maintenance_response():
        if not is_maintenance_mode_enabled():
            return None

        endpoint = request.endpoint or ""
        allowed_endpoints = {
            "static",
            "auth.logout",
            "system.system_logs",
            "system.database_maintenance",
            "system.restore_backup",
            "system.export_logs",
        }
        if endpoint in allowed_endpoints or endpoint.startswith("static"):
            return None

        state = get_maintenance_state()
        message = "系统正在数据库恢复维护模式中，请稍后再试。"
        wants_json = (
            request.path.startswith("/api/")
            or request.is_json
            or "application/json" in request.headers.get("Accept", "")
        )
        if wants_json:
            return jsonify({"error": message, "maintenance": state}), 503
        return (
            render_template(
                "base.html",
                page_title="维护模式",
                error_message=message,
                maintenance_state=state,
            ),
            503,
        )

    @app.before_request
    def load_request_context():
        maintenance_response = _maintenance_response()
        if maintenance_response is not None:
            g.current_staff = None
            return maintenance_response

        try:
            db_session = get_session()
            staff_id = session.get("staff_id")
            if staff_id:
                g.current_staff = StaffRepository(db_session).get_by_id(staff_id)
                if (
                    g.current_staff is None
                    or int(g.current_staff.employment_status) != int(EmploymentStatus.ACTIVE)
                ):
                    session.clear()
                    g.current_staff = None
            else:
                g.current_staff = None
        except SQLAlchemyError as error:
            close_session(error)
            g.current_staff = None
            message = "数据库连接暂不可用，可能正在恢复或重启，请稍后刷新。"
            wants_json = (
                request.path.startswith("/api/")
                or request.is_json
                or "application/json" in request.headers.get("Accept", "")
            )
            if is_maintenance_mode_enabled() and request.endpoint == "system.database_maintenance":
                # Only trust the session role for the maintenance page after DB access failed.
                staff_role = session.get("staff_role")
                if staff_role is not None:
                    try:
                        role = StaffRole(int(staff_role))
                    except (TypeError, ValueError):
                        role = None
                    if role is not None:
                        g.current_staff = SimpleNamespace(
                            staff_id=session.get("staff_id"),
                            staff_name="维护观察会话",
                            staff_auth=int(role),
                            role=role,
                            role_label=role.label,
                        )
                        return None
            if wants_json:
                return jsonify({"error": message}), 503
            return (
                render_template(
                    "base.html",
                    page_title="数据库连接暂不可用",
                    error_message=message,
                ),
                503,
            )
        return None

    @app.teardown_request
    def shutdown_request(error: BaseException | None) -> None:
        close_session(error)

    @app.get("/")
    def index():
        if session.get("staff_id"):
            return redirect(url_for("dashboard"))
        return redirect(url_for("auth.login"))

    @app.get("/dashboard")
    def dashboard():
        if not session.get("staff_id"):
            return redirect(url_for("auth.login"))
        if g.current_staff is None:
            session.clear()
            return redirect(url_for("auth.login"))
        db_session = get_session()
        role = resolve_role(g.current_staff)
        today = date.today()
        return render_template(
            "dashboard.html",
            page_title="工作台",
            today_date=f"{today.year}年{today.month}月{today.day}日",
            workspace=get_workspace(role),
            dashboard_sections=build_dashboard_sections(role),
            dashboard_metrics=get_dashboard_metrics(role, db_session),
        )

    @app.context_processor
    def inject_navigation():
        current_staff = getattr(g, "current_staff", None)
        current_role = resolve_role(current_staff)
        enum_context = {
            "BusinessStatus": BusinessStatus,
            "ProductStatus": ProductStatus,
            "PromotionType": PromotionType,
            "RecordStatus": RecordStatus,
            "StaffRole": StaffRole,
        }
        if current_role is None:
            return {"maintenance_state": get_maintenance_state(), **enum_context}
        return {
            **enum_context,
            "current_role": current_role,
            "maintenance_state": get_maintenance_state(),
            "navigation_sections": build_navigation(
                current_role,
                active_endpoint=request.endpoint,
            ),
        }

    app.register_blueprint(auth_bp)
    app.register_blueprint(staff_bp)
    app.register_blueprint(suppliers_bp)
    app.register_blueprint(products_bp)
    app.register_blueprint(members_bp)
    app.register_blueprint(promotions_bp)
    app.register_blueprint(pos_bp)
    app.register_blueprint(sales_bp)
    app.register_blueprint(inventory_bp)
    app.register_blueprint(reports_bp)
    app.register_blueprint(system_bp)
    app.register_blueprint(help_bp)

    return app
