"""LAN bootstrap entry point for the Flask application."""

from __future__ import annotations

import os
from pathlib import Path

from waitress import serve

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover - available after dependency installation
    load_dotenv = None

from app import create_app


def bootstrap_environment() -> None:
    """Load local environment variables when python-dotenv is available."""
    env_file = Path(__file__).resolve().parent / ".env"
    if load_dotenv is not None and env_file.exists():
        load_dotenv(env_file)


def _positive_int_from_env(name: str, default: int) -> int:
    raw_value = os.getenv(name)
    if raw_value is None or not raw_value.strip():
        return default
    try:
        value = int(raw_value)
    except ValueError as exc:
        raise ValueError(f"{name} must be a positive integer.") from exc
    if value <= 0:
        raise ValueError(f"{name} must be a positive integer.")
    return value


def resolve_lan_settings(app) -> tuple[str, int, int]:
    """Resolve Waitress host, port, and thread settings for LAN demos."""
    host = os.getenv("LAN_HOST", "0.0.0.0").strip() or "0.0.0.0"
    default_port = int(app.config.get("APP_PORT", 5000))
    port = _positive_int_from_env("LAN_PORT", default_port)
    threads = _positive_int_from_env("LAN_THREADS", 8)
    return host, port, threads


def main() -> None:
    bootstrap_environment()
    app = create_app()
    host, port, threads = resolve_lan_settings(app)
    print(
        f"Serving supermarket system on http://{host}:{port} "
        f"with {threads} Waitress threads."
    )
    serve(app, host=host, port=port, threads=threads)


if __name__ == "__main__":
    main()
