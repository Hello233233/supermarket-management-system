from __future__ import annotations

import pytest

from run_lan import resolve_lan_settings


def test_resolve_lan_settings_defaults_to_lan_host_app_port_and_eight_threads(
    app, monkeypatch
) -> None:
    monkeypatch.delenv("LAN_HOST", raising=False)
    monkeypatch.delenv("LAN_PORT", raising=False)
    monkeypatch.delenv("LAN_THREADS", raising=False)
    app.config["APP_PORT"] = 5050

    settings = resolve_lan_settings(app)

    assert settings == ("0.0.0.0", 5050, 8)


def test_resolve_lan_settings_uses_environment_overrides(app, monkeypatch) -> None:
    monkeypatch.setenv("LAN_HOST", "192.168.1.10")
    monkeypatch.setenv("LAN_PORT", "5055")
    monkeypatch.setenv("LAN_THREADS", "4")

    settings = resolve_lan_settings(app)

    assert settings == ("192.168.1.10", 5055, 4)


@pytest.mark.parametrize(
    ("env_name", "env_value", "message"),
    [
        ("LAN_PORT", "abc", "LAN_PORT must be a positive integer."),
        ("LAN_PORT", "0", "LAN_PORT must be a positive integer."),
        ("LAN_THREADS", "-1", "LAN_THREADS must be a positive integer."),
    ],
)
def test_resolve_lan_settings_rejects_invalid_numbers(
    app, monkeypatch, env_name: str, env_value: str, message: str
) -> None:
    monkeypatch.delenv("LAN_HOST", raising=False)
    monkeypatch.delenv("LAN_PORT", raising=False)
    monkeypatch.delenv("LAN_THREADS", raising=False)
    monkeypatch.setenv(env_name, env_value)

    with pytest.raises(ValueError, match=message):
        resolve_lan_settings(app)
