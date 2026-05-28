"""Database engine and session helpers."""

from __future__ import annotations

from flask import current_app, g
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker


def init_db(app) -> None:
    """Initialize the SQLAlchemy engine and session factory."""
    database_url = app.config.get("DATABASE_URL")
    if not database_url:
        from app.config import get_config

        database_url = get_config().build_database_url()
        app.config["DATABASE_URL"] = database_url

    connect_args: dict[str, object] = {}
    if database_url.startswith("sqlite"):
        connect_args["check_same_thread"] = False

    engine = create_engine(
        database_url,
        echo=app.config.get("SQL_ECHO", False),
        future=True,
        pool_pre_ping=True,
        connect_args=connect_args,
    )
    session_factory = sessionmaker(
        bind=engine, autoflush=False, expire_on_commit=False, future=True
    )

    app.extensions["db_engine"] = engine
    app.extensions["db_session_factory"] = session_factory


def get_engine() -> Engine:
    return current_app.extensions["db_engine"]


def get_session() -> Session:
    session = g.get("db_session")
    if session is None:
        session_factory = current_app.extensions["db_session_factory"]
        session = session_factory()
        g.db_session = session
    return session


def close_session(error: BaseException | None = None) -> None:
    session = g.pop("db_session", None)
    if session is None:
        return
    if error is not None:
        session.rollback()
    session.close()
