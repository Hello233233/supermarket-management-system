"""System log, backup, and restore workflows."""

from __future__ import annotations

import json
from collections.abc import Mapping
from datetime import date, datetime, time
from pathlib import Path

from flask import current_app
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    HelpDoc,
    Member,
    Order,
    Product,
    ProductBatch,
    PromotionStrategy,
    Staff,
    Supplier,
    SystemLog,
)
from app.repositories.system_repository import SystemRepository
from app.services.unit_of_work import UnitOfWork
from app.utils.errors import NotFoundError, ValidationError


class SystemService:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.system = SystemRepository(session)

    def list_logs(self, payload: Mapping[str, object]) -> dict[str, object]:
        operation_type = (
            str(payload.get("operation_type") or payload.get("operationType") or "").strip() or None
        )
        staff_id = str(payload.get("staff_id") or payload.get("staffId") or "").strip() or None
        start = self._parse_datetime(payload.get("start"), field_name="start", is_end=False)
        end = self._parse_datetime(payload.get("end"), field_name="end", is_end=True)
        logs = self.system.list_logs(
            operation_type=operation_type,
            staff_id=staff_id,
            start=start,
            end=end,
        )
        return {
            "filters": {
                "operationType": operation_type,
                "staffId": staff_id,
                "start": start.isoformat() if start else None,
                "end": end.isoformat() if end else None,
            },
            "logs": [self._serialize_log(log) for log in logs],
        }

    def create_backup(self, payload: Mapping[str, object], *, actor_id: str) -> dict[str, object]:
        reason = str(payload.get("reason") or "").strip() or None
        export_dir = Path(current_app.config["EXPORT_DIR"])
        export_dir.mkdir(parents=True, exist_ok=True)
        backup_path = export_dir / f"backup-{datetime.utcnow():%Y%m%d%H%M%S}.json"
        manifest = {
            "generated_at": datetime.utcnow().isoformat(),
            "reason": reason,
            "counts": {
                "staff": self._count(Staff),
                "suppliers": self._count(Supplier),
                "products": self._count(Product),
                "batches": self._count(ProductBatch),
                "members": self._count(Member),
                "orders": self._count(Order),
                "promotions": self._count(PromotionStrategy),
                "helpDocs": self._count(HelpDoc),
                "systemLogs": self._count(SystemLog),
            },
        }
        backup_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=True), encoding="utf-8")

        with UnitOfWork.from_session(self.session) as uow:
            uow.audit_logs.record(
                actor_id=actor_id,
                operation_type="system.backup",
                message="Created system backup manifest",
                metadata={"backup_path": str(backup_path), "reason": reason},
            )

        return {
            "status": "created",
            "backupPath": str(backup_path),
            "manifest": manifest,
        }

    def restore_backup(self, payload: Mapping[str, object], *, actor_id: str) -> dict[str, object]:
        backup_path = str(payload.get("backup_path") or payload.get("backupPath") or "").strip()
        if not backup_path:
            raise ValidationError("Backup path is required.")
        path = Path(backup_path)
        if not path.exists():
            raise NotFoundError(f"Backup file '{backup_path}' was not found.")
        reason = str(payload.get("reason") or "").strip() or None
        manifest = json.loads(path.read_text(encoding="utf-8"))

        with UnitOfWork.from_session(self.session) as uow:
            uow.audit_logs.record(
                actor_id=actor_id,
                operation_type="system.restore",
                message="Recorded system restore operation",
                metadata={"backup_path": str(path), "reason": reason},
            )

        return {
            "status": "restored",
            "backupPath": str(path),
            "manifest": manifest,
        }

    def _count(self, model) -> int:
        return int(self.session.scalar(select(func.count()).select_from(model)) or 0)

    @staticmethod
    def _serialize_log(log: SystemLog) -> dict[str, object]:
        parsed = SystemService._parse_log(log.operation_description)
        return {
            "logId": log.log_id,
            "staffId": log.staff_id,
            "operationType": log.operation_type,
            "message": parsed.get("message") or log.operation_description,
            "metadata": parsed.get("metadata", {}),
            "operationTime": log.operation_time.isoformat(),
        }

    @staticmethod
    def _parse_log(raw: str) -> dict[str, object]:
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            return {"message": raw, "metadata": {}}
        if not isinstance(parsed, dict):
            return {"message": raw, "metadata": {}}
        parsed.setdefault("message", raw)
        parsed.setdefault("metadata", {})
        return parsed

    @staticmethod
    def _parse_datetime(raw_value: object, *, field_name: str, is_end: bool) -> datetime | None:
        if raw_value in (None, ""):
            return None
        text = str(raw_value).strip()
        try:
            if "T" in text or " " in text:
                return datetime.fromisoformat(text)
            parsed_date = date.fromisoformat(text)
        except ValueError as exc:
            raise ValidationError(f"{field_name.title()} time is invalid.") from exc
        return datetime.combine(parsed_date, time.max if is_end else time.min)
