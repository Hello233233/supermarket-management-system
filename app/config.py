"""Centralized runtime configuration for the application."""

from __future__ import annotations

import os
from pathlib import Path
from urllib.parse import quote_plus

BASE_DIR = Path(__file__).resolve().parent.parent


def _as_bool(value: str | None, *, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


class BaseConfig:
    APP_ENV = os.getenv("APP_ENV", "development")
    SECRET_KEY = os.getenv("SECRET_KEY", "replace-me")
    DATABASE_URL = os.getenv("DATABASE_URL")

    APP_HOST = os.getenv("APP_HOST", "127.0.0.1")
    APP_PORT = int(os.getenv("APP_PORT", "5000"))

    SQL_SERVER_HOST = os.getenv("SQL_SERVER_HOST", "localhost")
    SQL_SERVER_PORT = int(os.getenv("SQL_SERVER_PORT", "1433"))
    SQL_SERVER_DATABASE = os.getenv("SQL_SERVER_DATABASE", "supermarket")
    SQL_SERVER_USERNAME = os.getenv("SQL_SERVER_USERNAME", "sa")
    SQL_SERVER_PASSWORD = os.getenv("SQL_SERVER_PASSWORD", "")
    SQL_SERVER_DRIVER = os.getenv("SQL_SERVER_DRIVER", "ODBC Driver 18 for SQL Server")
    SQL_SERVER_TRUST_SERVER_CERTIFICATE = _as_bool(
        os.getenv("SQL_SERVER_TRUST_SERVER_CERTIFICATE"),
        default=True,
    )
    SQL_SERVER_BACKUP_DIR = os.getenv("SQL_SERVER_BACKUP_DIR")

    LOG_DIR = Path(os.getenv("LOG_DIR", str(BASE_DIR / "logs")))
    EXPORT_DIR = Path(os.getenv("EXPORT_DIR", str(BASE_DIR / "exports")))
    MAINTENANCE_STATE_DIR = os.getenv("MAINTENANCE_STATE_DIR")
    MAINTENANCE_LOCK_STALE_MINUTES = int(os.getenv("MAINTENANCE_LOCK_STALE_MINUTES", "120"))

    SQL_ECHO = _as_bool(os.getenv("SQL_ECHO"), default=False)
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = _as_bool(os.getenv("SESSION_COOKIE_SECURE"), default=False)
    TEMPLATES_AUTO_RELOAD = True

    @classmethod
    def build_odbc_connection_string(cls) -> str:
        """Build the exact PyODBC connection string used by successful probes."""
        server = cls.SQL_SERVER_HOST
        if cls.SQL_SERVER_PORT and cls.SQL_SERVER_PORT != 1433:
            server = f"tcp:{server},{cls.SQL_SERVER_PORT}"

        parts = [
            f"DRIVER={{{cls.SQL_SERVER_DRIVER}}}",
            f"SERVER={server}",
            f"DATABASE={cls.SQL_SERVER_DATABASE}",
            f"UID={cls.SQL_SERVER_USERNAME}",
            f"PWD={cls.SQL_SERVER_PASSWORD}",
        ]
        if cls.SQL_SERVER_TRUST_SERVER_CERTIFICATE:
            parts.append("TrustServerCertificate=yes")
        return ";".join(parts)

    @classmethod
    def build_database_url(cls) -> str:
        if cls.DATABASE_URL:
            return cls.DATABASE_URL

        connection_string = cls.build_odbc_connection_string()
        return f"mssql+pyodbc:///?odbc_connect={quote_plus(connection_string)}"


class DevelopmentConfig(BaseConfig):
    DEBUG = True


class TestingConfig(BaseConfig):
    TESTING = True
    WTF_CSRF_ENABLED = False


class ProductionConfig(BaseConfig):
    DEBUG = False


CONFIG_BY_ENV = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}


def get_config():
    """Resolve the active config class."""
    return CONFIG_BY_ENV.get(os.getenv("APP_ENV", "development"), DevelopmentConfig)
