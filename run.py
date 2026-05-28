"""Local bootstrap entry point for the Flask application."""

from __future__ import annotations

from pathlib import Path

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


def main() -> None:
    bootstrap_environment()
    app = create_app()
    app.run(
        host=app.config["APP_HOST"],
        port=app.config["APP_PORT"],
        debug=app.config.get("DEBUG", False),
    )


if __name__ == "__main__":
    main()
