"""Centralized runtime configuration placeholders for the application."""

from __future__ import annotations

import os
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent


def _as_bool(value: str | None, *, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


class BaseConfig:
    APP_ENV = os.getenv("APP_ENV", "development")
    SECRET_KEY = os.getenv("SECRET_KEY", "replace-me")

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

    LOG_DIR = Path(os.getenv("LOG_DIR", str(BASE_DIR / "logs")))
    EXPORT_DIR = Path(os.getenv("EXPORT_DIR", str(BASE_DIR / "exports")))

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"

    @classmethod
    def database_url(cls) -> str:
        return (
            "mssql+pyodbc://"
            f"{cls.SQL_SERVER_USERNAME}:{cls.SQL_SERVER_PASSWORD}"
            f"@{cls.SQL_SERVER_HOST}:{cls.SQL_SERVER_PORT}/{cls.SQL_SERVER_DATABASE}"
            f"?driver={cls.SQL_SERVER_DRIVER.replace(' ', '+')}"
            f"&TrustServerCertificate={'yes' if cls.SQL_SERVER_TRUST_SERVER_CERTIFICATE else 'no'}"
        )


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
