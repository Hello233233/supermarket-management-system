"""Structured audit logging helpers."""

from __future__ import annotations

import json
from datetime import datetime

from app.repositories.system_repository import SystemRepository


class AuditLogService:
    def __init__(self, system_repository: SystemRepository) -> None:
        self.system_repository = system_repository

    def record(
        self,
        *,
        actor_id: str,
        operation_type: str,
        message: str,
        metadata: dict | None = None,
        occurred_at: datetime | None = None,
    ) -> None:
        payload = {
            "message": message,
            "metadata": metadata or {},
        }
        self.system_repository.add_log(
            staff_id=actor_id,
            operation_type=operation_type,
            operation_description=json.dumps(payload, ensure_ascii=True, default=str),
            operation_time=occurred_at,
        )
