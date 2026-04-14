"""Flask application factory and request lifecycle hooks."""

from __future__ import annotations

from pathlib import Path

from flask import Flask, g, redirect, render_template, session, url_for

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
from app.repositories.staff_repository import StaffRepository
from app.utils.db import close_session, get_session, init_db
from app.utils.errors import register_error_handlers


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

    @app.before_request
    def load_request_context() -> None:
        db_session = get_session()
        staff_id = session.get("staff_id")
        if staff_id:
            g.current_staff = StaffRepository(db_session).get_by_id(staff_id)
        else:
            g.current_staff = None

    @app.teardown_request
    def shutdown_request(error: BaseException | None) -> None:
        close_session(error)

    @app.get("/")
    def index():
        if session.get("staff_id"):
            if g.current_staff and int(g.current_staff.staff_auth) == 0:
                return redirect(url_for("staff.list_staff"))
            return redirect(url_for("dashboard"))
        return redirect(url_for("auth.login"))

    @app.get("/dashboard")
    def dashboard():
        if not session.get("staff_id"):
            return redirect(url_for("auth.login"))
        if g.current_staff and int(g.current_staff.staff_auth) == 0:
            return redirect(url_for("staff.list_staff"))
        return render_template("dashboard.html", page_title="Dashboard")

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
