"""System log and help repository."""

from __future__ import annotations

import json
from datetime import datetime

from sqlalchemy import select

from app.models.help_doc import HelpDoc
from app.models.system_log import SystemLog
from app.repositories.base import BaseRepository


class SystemRepository(BaseRepository):
    def add_log(
        self,
        *,
        staff_id: str,
        operation_type: str,
        operation_description: str,
        operation_time: datetime | None = None,
    ) -> SystemLog:
        log = SystemLog(
            staff_id=staff_id,
            operation_type=operation_type,
            operation_description=operation_description,
            operation_time=operation_time or datetime.utcnow(),
        )
        self.session.add(log)
        return log

    def list_logs(
        self,
        *,
        operation_type: str | None = None,
        staff_id: str | None = None,
        start: datetime | None = None,
        end: datetime | None = None,
    ) -> list[SystemLog]:
        statement = select(SystemLog).order_by(SystemLog.operation_time.desc())
        if operation_type:
            statement = statement.where(SystemLog.operation_type == operation_type)
        if staff_id:
            statement = statement.where(SystemLog.staff_id == staff_id)
        if start:
            statement = statement.where(SystemLog.operation_time >= start)
        if end:
            statement = statement.where(SystemLog.operation_time <= end)
        return list(self.session.scalars(statement))

    def find_log_by_metadata(
        self, *, operation_type: str, metadata_key: str, metadata_value: str
    ) -> SystemLog | None:
        for log in self.list_logs(operation_type=operation_type):
            try:
                payload = json.loads(log.operation_description)
            except json.JSONDecodeError:
                continue
            metadata = payload.get("metadata", {})
            if str(metadata.get(metadata_key)) == metadata_value:
                return log
        return None

    def get_help_doc(self, module_name: str) -> HelpDoc | None:
        return self.session.get(HelpDoc, module_name)

    def upsert_help_doc(self, module_name: str, title: str, content: str) -> HelpDoc:
        document = self.session.get(HelpDoc, module_name)
        if document is None:
            document = HelpDoc(
                module_file_name=module_name,
                help_title=title,
                help_content=content,
            )
            self.session.add(document)
        else:
            document.help_title = title
            document.help_content = content
        return document
