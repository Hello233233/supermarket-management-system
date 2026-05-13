"""Cross-process database maintenance mode state and restore locking."""

from __future__ import annotations

import json
import os
import socket
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timedelta

from app.utils.formatting import format_audit_display
from pathlib import Path
from typing import Any

from flask import current_app

from app.utils.errors import ConflictError


def _empty_state() -> dict[str, Any]:
    return {
        "enabled": False,
        "reason": None,
        "actorId": None,
        "stage": None,
        "message": None,
        "startedAt": None,
        "endedAt": None,
        "owner": None,
    }


def _maintenance_dir() -> Path:
    configured = current_app.config.get("MAINTENANCE_STATE_DIR")
    base_dir = (
        Path(configured)
        if configured
        else Path(current_app.config["LOG_DIR"]) / "maintenance"
    )
    base_dir.mkdir(parents=True, exist_ok=True)
    return base_dir


def _state_path() -> Path:
    return _maintenance_dir() / "state.json"


def _lock_path() -> Path:
    return _maintenance_dir() / "restore.lock"


def _read_json_file(path: Path) -> dict[str, Any]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return {}
    return payload if isinstance(payload, dict) else {}


def _write_json_file(path: Path, payload: dict[str, Any]) -> None:
    tmp_path = path.with_suffix(f".{uuid.uuid4().hex}.tmp")
    tmp_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp_path, path)


def get_maintenance_state() -> dict[str, Any]:
    state = _empty_state()
    state.update(_read_json_file(_state_path()))
    return state


def is_maintenance_mode_enabled() -> bool:
    return bool(get_maintenance_state().get("enabled"))


def enter_maintenance_mode(
    *,
    reason: str | None,
    actor_id: str,
    stage: str,
    message: str,
) -> dict[str, Any]:
    now_str = format_audit_display(datetime.utcnow())
    state = get_maintenance_state()
    state.update(
        {
            "enabled": True,
            "reason": reason,
            "actorId": actor_id,
            "stage": stage,
            "message": message,
            "startedAt": state.get("startedAt") or now_str,
            "endedAt": None,
            "owner": _owner_payload(),
        }
    )
    _write_json_file(_state_path(), state)
    return state


def update_maintenance_stage(*, stage: str, message: str) -> dict[str, Any]:
    state = get_maintenance_state()
    state.update({"stage": stage, "message": message})
    _write_json_file(_state_path(), state)
    return state


def exit_maintenance_mode(*, stage: str, message: str) -> dict[str, Any]:
    state = get_maintenance_state()
    state.update(
        {
            "enabled": False,
            "stage": stage,
            "message": message,
            "endedAt": format_audit_display(datetime.utcnow()),
        }
    )
    _write_json_file(_state_path(), state)
    return state


@contextmanager
def acquire_restore_lock(*, actor_id: str, reason: str | None) -> Iterator[dict[str, Any]]:
    token = uuid.uuid4().hex
    path = _lock_path()
    lock_payload = {
        "token": token,
        "actorId": actor_id,
        "reason": reason,
        "createdAt": format_audit_display(datetime.utcnow()),
        "owner": _owner_payload(),
    }
    _remove_stale_lock(path)

    flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY
    try:
        descriptor = os.open(str(path), flags)
    except FileExistsError as exc:
        existing = _read_json_file(path)
        owner = existing.get("owner") or {}
        created_at = existing.get("createdAt") or "未知时间"
        raise ConflictError(
            "已有数据库恢复任务正在执行，请等待当前恢复完成后再试。"
            f" 锁定时间：{created_at}，执行者：{existing.get('actorId') or '未知'}，"
            f"主机：{owner.get('host') or '未知'}。"
        ) from exc

    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as lock_file:
            json.dump(lock_payload, lock_file, ensure_ascii=False, indent=2)
        yield lock_payload
    finally:
        current = _read_json_file(path)
        if current.get("token") == token:
            try:
                path.unlink()
            except FileNotFoundError:
                pass


def _remove_stale_lock(path: Path) -> None:
    payload = _read_json_file(path)
    if not payload:
        return

    raw_created_at = str(payload.get("createdAt") or "")
    try:
        created_at = datetime.fromisoformat(raw_created_at)
    except ValueError:
        return

    stale_minutes = int(current_app.config.get("MAINTENANCE_LOCK_STALE_MINUTES") or 120)
    if datetime.utcnow() - created_at <= timedelta(minutes=stale_minutes):
        return

    try:
        path.unlink()
    except FileNotFoundError:
        pass


def _owner_payload() -> dict[str, Any]:
    return {
        "host": socket.gethostname(),
        "pid": os.getpid(),
    }
