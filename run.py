"""Local bootstrap entry point for the Flask application."""

from __future__ import annotations

from pathlib import Path

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover - available after dependency installation
    load_dotenv = None


def bootstrap_environment() -> None:
    """Load local environment variables when python-dotenv is available."""
    env_file = Path(__file__).resolve().parent / ".env"
    if load_dotenv is not None and env_file.exists():
        load_dotenv(env_file)


def main() -> None:
    bootstrap_environment()
    raise RuntimeError(
        "Application factory is not implemented yet. Complete T009 before running the server."
    )


if __name__ == "__main__":
    main()
