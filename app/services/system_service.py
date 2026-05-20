"""System log, backup, and restore workflows."""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from datetime import datetime, time, timedelta
from io import BytesIO
from math import ceil
from pathlib import Path
from uuid import uuid4

from flask import current_app, g
from openpyxl import Workbook
from sqlalchemy import text
from sqlalchemy.orm import Session
from werkzeug.utils import secure_filename

from app.models import SystemLog
from app.repositories.system_repository import SystemRepository
from app.services.sales_query_service import SalesQueryService
from app.services.unit_of_work import UnitOfWork
from app.utils.errors import ConflictError, DatabaseOperationError, ValidationError
from app.utils.formatting import format_audit_display, format_audit_export
from app.utils.maintenance import (
    acquire_restore_lock,
    enter_maintenance_mode,
    exit_maintenance_mode,
    get_maintenance_state,
    update_maintenance_stage,
)

OPERATION_TYPE_LABELS = {
    "auth.login_failed": "登录失败",
    "auth.login_blocked": "登录被阻止",
    "auth.login": "登录系统",
    "auth.logout": "退出系统",
    "checkout.complete": "完成结账",
    "inventory.inbound_note": "登记入库备注",
    "inventory.scrap_reason": "登记报废原因",
    "inventory.shelf_remove_reason": "登记下架原因",
    "member.create": "创建会员",
    "member.update": "更新会员",
    "member.delete": "删除会员",
    "points.accrue": "增加积分",
    "points.rollback": "回退积分",
    "product.create": "创建商品",
    "product.update": "更新商品",
    "promotion.create": "创建促销策略",
    "promotion.update": "更新促销策略",
    "staff.create": "创建员工",
    "staff.update": "更新员工",
    "stock.inbound": "增加仓库库存",
    "stock.inbound_revert": "回退入库库存",
    "stock.putaway": "商品上架",
    "stock.transfer": "货架移位",
    "stock.shelf_remove": "商品下架",
    "stock.scrap": "库存报废",
    "stock.rollback_sale": "回退销售库存",
    "stock.sale": "扣减销售库存",
    "supplier.create": "创建供应商",
    "supplier.update": "更新供应商",
    "supplier.disable": "停用供应商",
    "system.backup": "创建 SQL Server 备份",
    "system.maintenance.enter": "进入数据库维护模式",
    "system.maintenance.exit": "退出数据库维护模式",
    "system.restore": "执行 SQL Server 恢复",
    "system.restore.connection_rebuild": "重建数据库连接",
    "void.approve": "批准作废申请",
    "void.reject": "驳回作废申请",
    "void.request": "提交作废申请",
    "void.pending_review": "作废申请进入待审",
}


class SystemService:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.system = SystemRepository(session)

    def database_maintenance_audit(self) -> dict[str, object]:
        configured_database = self._configured_database_name()
        return {
            "restoreConfirmation": configured_database,
            "maintenanceState": get_maintenance_state(),
        }

    def list_logs(self, payload: Mapping[str, object]) -> dict[str, object]:
        parsed_filters = self._parse_log_filters(payload)
        operation_type = parsed_filters["operation_type"]
        staff_id = parsed_filters["staff_id"]
        start = parsed_filters["start"]
        end = parsed_filters["end"]
        page = self._parse_positive_int(payload.get("page"), default=1)
        page_size = 60

        logs, total = self.system.list_logs(
            operation_type=operation_type,
            staff_id=staff_id,
            start=start,
            end=end,
            page=page,
            page_size=page_size,
        )
        total_pages = max(1, ceil(total / page_size)) if total else 1

        if total and page > total_pages:
            page = total_pages
            logs, total = self.system.list_logs(
                operation_type=operation_type,
                staff_id=staff_id,
                start=start,
                end=end,
                page=page,
                page_size=page_size,
            )
            total_pages = max(1, ceil(total / page_size)) if total else 1

        filter_query = self._build_log_filter_query(
            operation_type=operation_type,
            staff_id=staff_id,
            start=start,
            end=end,
        )
        return {
            "filters": {
                "operationType": operation_type,
                "staffId": staff_id,
                "start": filter_query.get("start"),
                "end": filter_query.get("end"),
                "page": page,
                "pageSize": page_size,
            },
            "filterQuery": filter_query,
            "total": total,
            "totalPages": total_pages,
            "hasPrevious": page > 1,
            "hasNext": page < total_pages,
            "logs": [self._serialize_log(log) for log in logs],
        }

    def export_logs(self, payload: Mapping[str, object]) -> tuple[BytesIO, str]:
        parsed_filters = self._parse_log_filters(payload)
        logs, _total = self.system.list_logs(
            operation_type=parsed_filters["operation_type"],
            staff_id=parsed_filters["staff_id"],
            start=parsed_filters["start"],
            end=parsed_filters["end"],
            page=1,
            page_size=None,
        )

        workbook = Workbook()
        sheet = workbook.active
        sheet.title = "系统日志"
        sheet.append(["操作时间", "操作人", "操作类型", "操作类型名称", "内容", "结构化元数据"])
        for log in logs:
            serialized = self._serialize_log(log, export=True)
            sheet.append(
                [
                    serialized["operationTime"],
                    serialized["staffId"],
                    serialized["operationType"],
                    serialized["operationTypeLabel"],
                    serialized["message"],
                    json.dumps(
                        serialized["metadata"],
                        ensure_ascii=False,
                        sort_keys=True,
                    ),
                ]
            )

        filename = f"system-logs-{datetime.utcnow():%Y%m%d%H%M%S%f}.xlsx"
        stream = BytesIO()
        workbook.save(stream)
        stream.seek(0)
        return stream, filename

    def create_backup(self, payload: Mapping[str, object], *, actor_id: str) -> dict[str, object]:
        reason = str(payload.get("reason") or "").strip()
        if not reason:
            raise ValidationError("备份原因不能为空。")

        generated_at = datetime.utcnow()
        configured_database = self._configured_database_name()
        backup_dir, backup_dir_source = self._resolve_backup_directory()
        backup_file_name = self._build_backup_file_name(configured_database, generated_at)
        backup_path = backup_dir / backup_file_name

        try:
            database_name = self._execute_sql_server_backup(
                backup_path=backup_path,
                expected_database=configured_database,
            )
            self._verify_sql_server_backup(
                backup_path=backup_path,
                expected_database=database_name,
            )
        except Exception as exc:
            friendly_message = self._format_backup_failure_message(exc, backup_dir_source)
            result = {
                "status": "failed",
                "backupPath": str(backup_path),
                "backupFileName": backup_file_name,
                "generatedAt": format_audit_display(generated_at),
                "database": configured_database,
                "reason": reason,
                "message": friendly_message,
                "backupDirectorySource": backup_dir_source,
                "verificationMethod": "RESTORE HEADERONLY + VERIFYONLY",
            }
            self._record_backup_log(actor_id=actor_id, result=result, error=str(exc))
            if isinstance(exc, DatabaseOperationError):
                raise DatabaseOperationError(result["message"]) from exc
            raise DatabaseOperationError(result["message"]) from exc

        result = {
            "status": "created",
            "backupPath": str(backup_path),
            "backupFileName": backup_file_name,
            "generatedAt": format_audit_display(generated_at),
            "database": database_name,
            "reason": reason,
            "message": "已完成 SQL Server .bak 备份，并通过 RESTORE HEADERONLY / VERIFYONLY 校验。",
            "backupDirectorySource": backup_dir_source,
            "verificationMethod": "RESTORE HEADERONLY + VERIFYONLY",
        }
        self._record_backup_log(actor_id=actor_id, result=result)
        return result

    def restore_backup(self, payload: Mapping[str, object], *, actor_id: str) -> dict[str, object]:
        database_name = self._configured_database_name()
        reason = str(payload.get("reason") or "").strip() or None
        backup_reference = self._restore_backup_reference(payload)
        expected_confirmation = database_name
        confirmation = str(
            payload.get("confirmation")
            or payload.get("confirm_restore")
            or payload.get("confirmRestore")
            or ""
        ).strip()
        if confirmation.casefold() != expected_confirmation.casefold():
            self._record_restore_log(
                actor_id=actor_id,
                status="cancelled",
                stage="confirmation",
                backup_path=backup_reference,
                reason=reason,
                message="SQL Server .bak 恢复已取消：强确认内容不正确。",
                error="恢复确认不正确。",
            )
            raise ValidationError(f"恢复确认不正确，请输入 {expected_confirmation}。")

        if not self._truthy(
            payload.get("acknowledge_restore")
            or payload.get("acknowledgeRestore")
            or payload.get("acknowledge_risk")
        ):
            self._record_restore_log(
                actor_id=actor_id,
                status="cancelled",
                stage="confirmation",
                backup_path=backup_reference,
                reason=reason,
                message="SQL Server .bak 恢复已取消：未勾选风险确认。",
                error="未确认恢复风险。",
            )
            raise ValidationError("必须确认已理解恢复会覆盖当前业务库。")

        safety_backup: dict[str, object] | None = None
        connection_rebuild: dict[str, object] | None = None
        restore_metadata: dict[str, object] | None = None
        stage = "maintenance_enter"
        maintenance_entered = False
        completed_at: str | None = None
        backup_path_text = backup_reference

        try:
            with acquire_restore_lock(actor_id=actor_id, reason=reason):
                backup_path, restore_source = self._resolve_restore_backup_path(payload)
                backup_path_text = str(backup_path)

                self._enter_restore_maintenance_mode(actor_id=actor_id, reason=reason)
                maintenance_entered = True

                stage = "safety_backup"
                update_maintenance_stage(
                    stage=stage,
                    message="正在创建恢复前安全备份。",
                )
                safety_backup = self.create_backup(
                    {"reason": f"恢复前安全备份：{reason or '管理员恢复 SQL Server .bak'}"},
                    actor_id=actor_id,
                )

                stage = "exclusive_access"
                update_maintenance_stage(
                    stage=stage,
                    message="正在关闭应用数据库连接并准备 SQL Server 独占访问。",
                )
                self._close_application_database_connections()

                stage = "restore"
                update_maintenance_stage(
                    stage=stage,
                    message="正在执行 SQL Server RESTORE DATABASE。",
                )
                restore_metadata = self._execute_sql_server_restore(
                    backup_path=backup_path,
                    expected_database=database_name,
                )

                stage = "connection_rebuild"
                update_maintenance_stage(
                    stage=stage,
                    message="正在重建应用数据库连接。",
                )
                connection_rebuild = self._rebuild_application_database_connections(
                    actor_id=actor_id,
                    reason=reason,
                )
                completed_at = format_audit_display(datetime.utcnow())

                result = {
                    "status": "restored",
                    "backupPath": backup_path_text,
                    "restoreSource": restore_source,
                    "database": database_name,
                    "reason": reason,
                    "restoredAt": completed_at,
                    "safetyBackup": safety_backup,
                    "connectionRebuild": connection_rebuild,
                    "restoreMetadata": restore_metadata,
                    "maintenance": get_maintenance_state(),
                    "message": "已完成 SQL Server .bak 恢复，并重建应用数据库连接。",
                }
                self._record_restore_log(
                    actor_id=actor_id,
                    status="restored",
                    stage="completed",
                    backup_path=backup_path_text,
                    reason=reason,
                    message="已完成 SQL Server .bak 恢复。",
                    safety_backup=safety_backup,
                    connection_rebuild=connection_rebuild,
                    restore_metadata=restore_metadata,
                    restored_at=completed_at,
                )
                return result
        except ConflictError:
            self._record_restore_log(
                actor_id=actor_id,
                status="cancelled",
                stage="restore_lock",
                backup_path=backup_path_text,
                reason=reason,
                message="SQL Server .bak 恢复已取消：已有恢复任务正在执行。",
                error="已有数据库恢复任务正在执行。",
            )
            raise
        except Exception as exc:
            error_message = self._format_restore_failure_message(exc)
            self._record_restore_log(
                actor_id=actor_id,
                status="failed",
                stage=stage,
                backup_path=backup_path_text,
                reason=reason,
                message="SQL Server .bak 恢复失败。",
                safety_backup=safety_backup,
                connection_rebuild=connection_rebuild,
                restore_metadata=restore_metadata,
                error=error_message,
            )
            if isinstance(exc, DatabaseOperationError):
                raise DatabaseOperationError(error_message) from exc
            if isinstance(exc, ValidationError):
                raise
            raise DatabaseOperationError(error_message) from exc
        finally:
            if maintenance_entered:
                self._exit_restore_maintenance_mode(actor_id=actor_id, reason=reason)

    @staticmethod
    def _restore_backup_reference(payload: Mapping[str, object]) -> str:
        raw_path = str(
            payload.get("backup_path")
            or payload.get("backupPath")
            or payload.get("server_backup_path")
            or payload.get("serverBackupPath")
            or ""
        ).strip()
        if raw_path:
            return raw_path
        uploaded_file = payload.get("backup_file") or payload.get("backupFile")
        filename = str(getattr(uploaded_file, "filename", "") or "").strip()
        return filename

    def _resolve_restore_backup_path(self, payload: Mapping[str, object]) -> tuple[Path, str]:
        uploaded_file = payload.get("backup_file") or payload.get("backupFile")
        filename = str(getattr(uploaded_file, "filename", "") or "").strip()
        if uploaded_file is not None and filename:
            safe_name = secure_filename(filename)
            if not safe_name or not safe_name.lower().endswith(".bak"):
                raise ValidationError("只能上传 SQL Server .bak 备份文件。")
            backup_dir, _source = self._resolve_backup_directory()
            backup_dir.mkdir(parents=True, exist_ok=True)
            target_path = (
                backup_dir / f"restore-upload-{datetime.utcnow():%Y%m%d%H%M%S}-{safe_name}"
            )
            uploaded_file.save(target_path)
            return target_path, "uploaded"

        raw_path = str(
            payload.get("backup_path")
            or payload.get("backupPath")
            or payload.get("server_backup_path")
            or payload.get("serverBackupPath")
            or ""
        ).strip()
        if not raw_path:
            raise ValidationError("请选择或填写 SQL Server .bak 备份文件。")
        path = Path(raw_path)
        if path.suffix.lower() != ".bak":
            raise ValidationError("只能恢复 SQL Server .bak 备份文件。")
        return path, "server_path"

    def _enter_restore_maintenance_mode(self, *, actor_id: str, reason: str | None) -> None:
        state = enter_maintenance_mode(
            reason=reason,
            actor_id=actor_id,
            stage="maintenance_enter",
            message="数据库恢复维护模式已开启。",
        )
        self._record_maintenance_log(
            actor_id=actor_id,
            operation_type="system.maintenance.enter",
            message="已进入数据库恢复维护模式。",
            state=state,
            reason=reason,
        )

    def _exit_restore_maintenance_mode(self, *, actor_id: str, reason: str | None) -> None:
        state = exit_maintenance_mode(
            stage="maintenance_exit",
            message="数据库恢复维护模式已关闭。",
        )
        self._record_maintenance_log(
            actor_id=actor_id,
            operation_type="system.maintenance.exit",
            message="已退出数据库恢复维护模式。",
            state=state,
            reason=reason,
        )

    def _record_maintenance_log(
        self,
        *,
        actor_id: str,
        operation_type: str,
        message: str,
        state: Mapping[str, object],
        reason: str | None,
    ) -> None:
        self._record_audit_event(
            actor_id=actor_id,
            operation_type=operation_type,
            message=message,
            metadata={
                "reason": reason,
                "maintenance": dict(state),
            },
        )

    def _configured_database_name(self) -> str:
        configured = str(current_app.config.get("SQL_SERVER_DATABASE") or "").strip()
        return configured or "supermarket"

    def _resolve_backup_directory(self) -> tuple[Path, str]:
        configured = str(current_app.config.get("SQL_SERVER_BACKUP_DIR") or "").strip()
        if configured:
            return Path(configured).expanduser(), "configured"

        server_default = self._fetch_sql_server_default_backup_directory()
        if server_default:
            return Path(server_default), "server_default"

        export_dir = Path(current_app.config["EXPORT_DIR"]).expanduser().resolve()
        export_dir.mkdir(parents=True, exist_ok=True)
        return export_dir, "app_export"

    def _fetch_sql_server_default_backup_directory(self) -> str | None:
        bind = self.session.get_bind()
        engine = getattr(bind, "engine", bind)
        if engine.dialect.name != "mssql":
            return None

        queries = [
            "SELECT CAST(SERVERPROPERTY('InstanceDefaultBackupPath') AS nvarchar(4000))",
            """
DECLARE @BackupDirectory NVARCHAR(4000);
EXEC master.dbo.xp_instance_regread
    N'HKEY_LOCAL_MACHINE',
    N'Software\\Microsoft\\MSSQLServer\\MSSQLServer',
    N'BackupDirectory',
    @BackupDirectory OUTPUT;
SELECT @BackupDirectory AS BackupDirectory;
""".strip(),
        ]

        for statement in queries:
            try:
                with engine.connect() as connection:
                    value = connection.exec_driver_sql(statement).scalar_one_or_none()
            except Exception:
                continue
            text = str(value or "").strip()
            if text:
                return text
        return None

    @staticmethod
    def _build_backup_file_name(database_name: str, generated_at: datetime) -> str:
        safe_database = re.sub(r"[^A-Za-z0-9_.-]+", "_", database_name).strip("._") or "database"
        return f"{safe_database}-full-{generated_at:%Y%m%d%H%M%S}-{uuid4().hex[:8]}.bak"

    def _execute_sql_server_backup(self, *, backup_path: Path, expected_database: str) -> str:
        bind = self.session.get_bind()
        engine = getattr(bind, "engine", bind)
        if engine.dialect.name != "mssql":
            raise DatabaseOperationError("当前数据库连接不是 SQL Server，无法执行真实 .bak 备份。")

        backup_path_str = str(backup_path)
        raw_connection = self._open_sql_server_maintenance_connection()
        try:
            database_name = str(
                self._execute_sql_server_scalar(raw_connection, "SELECT DB_NAME()")
                or expected_database
            ).strip() or expected_database
            statement = (
                f"BACKUP DATABASE {self._quote_sql_server_identifier(database_name)} "
                f"TO DISK = {self._quote_sql_server_literal(backup_path_str)} "
                "WITH COPY_ONLY, INIT, CHECKSUM"
            )
            self._execute_sql_server_statement(raw_connection, statement)
        finally:
            raw_connection.close()
        return database_name

    def _verify_sql_server_backup(self, *, backup_path: Path, expected_database: str) -> None:
        bind = self.session.get_bind()
        engine = getattr(bind, "engine", bind)
        if engine.dialect.name != "mssql":
            raise DatabaseOperationError("当前数据库连接不是 SQL Server，无法验证真实 .bak 备份。")

        backup_path_str = str(backup_path)
        raw_connection = self._open_sql_server_maintenance_connection()
        try:
            header_statement = (
                f"RESTORE HEADERONLY FROM DISK = {self._quote_sql_server_literal(backup_path_str)}"
            )
            header_row, header_columns = self._execute_sql_server_header(
                raw_connection,
                header_statement,
            )
            if not header_row:
                raise DatabaseOperationError(
                    "SQL Server .bak 备份校验失败：RESTORE HEADERONLY 未返回备份头信息。"
                )

            database_name = ""
            if "DatabaseName" in header_columns:
                index = header_columns.index("DatabaseName")
                database_name = str(header_row[index] or "").strip()
            if database_name and database_name.casefold() != expected_database.casefold():
                raise DatabaseOperationError(
                    "SQL Server .bak 备份校验失败：备份头中的数据库名称与当前业务库不一致。"
                )

            verify_statement = (
                f"RESTORE VERIFYONLY FROM DISK = {self._quote_sql_server_literal(backup_path_str)} "
                "WITH CHECKSUM"
            )
            self._execute_sql_server_statement(raw_connection, verify_statement)
        finally:
            raw_connection.close()

    def _open_sql_server_maintenance_connection(self, *, database: str | None = None):
        try:
            import pyodbc
        except ImportError as exc:
            raise DatabaseOperationError(
                "当前环境缺少 pyodbc，无法执行 SQL Server 维护连接。"
            ) from exc

        try:
            connection = pyodbc.connect(
                self._build_sql_server_maintenance_connection_string(database=database),
                autocommit=True,
            )
        except Exception as exc:
            raise DatabaseOperationError(f"无法建立 SQL Server 维护连接：{exc}") from exc
        return connection

    @staticmethod
    def _build_sql_server_maintenance_connection_string(*, database: str | None = None) -> str:
        driver = str(current_app.config.get("SQL_SERVER_DRIVER") or "ODBC Driver 18 for SQL Server")
        host = str(current_app.config.get("SQL_SERVER_HOST") or "localhost").strip()
        port = int(current_app.config.get("SQL_SERVER_PORT") or 1433)
        selected_database = str(
            database or current_app.config.get("SQL_SERVER_DATABASE") or "supermarket"
        ).strip()
        username = str(current_app.config.get("SQL_SERVER_USERNAME") or "sa").strip()
        password = str(current_app.config.get("SQL_SERVER_PASSWORD") or "")

        server = host
        if port and port != 1433:
            server = f"tcp:{server},{port}"

        parts = [
            f"DRIVER={{{driver}}}",
            f"SERVER={server}",
            f"DATABASE={selected_database}",
            f"UID={username}",
            f"PWD={password}",
        ]
        if current_app.config.get("SQL_SERVER_TRUST_SERVER_CERTIFICATE"):
            parts.append("TrustServerCertificate=yes")
        return ";".join(parts)

    def _record_backup_log(
        self,
        *,
        actor_id: str,
        result: Mapping[str, object],
        error: str | None = None,
    ) -> None:
        status = str(result.get("status") or "")
        message = (
            "已完成 SQL Server .bak 备份。"
            if status == "created"
            else "SQL Server .bak 备份失败。"
        )
        metadata = {
            "status": status,
            "backup_path": result.get("backupPath"),
            "backup_file_name": result.get("backupFileName"),
            "generated_at": result.get("generatedAt"),
            "database": result.get("database"),
            "reason": result.get("reason"),
            "backup_directory_source": result.get("backupDirectorySource"),
            "verification_method": result.get("verificationMethod"),
        }
        if error:
            metadata["error"] = error

        with UnitOfWork.from_session(self.session) as uow:
            uow.audit_logs.record(
                actor_id=actor_id,
                operation_type="system.backup",
                message=message,
                metadata=metadata,
            )

    def _execute_sql_server_restore(
        self,
        *,
        backup_path: Path,
        expected_database: str,
    ) -> dict[str, object]:
        engine = current_app.extensions.get("db_engine")
        if engine is None or engine.dialect.name != "mssql":
            raise DatabaseOperationError("当前数据库连接不是 SQL Server，无法执行真实 .bak 恢复。")

        backup_path_str = str(backup_path)
        raw_connection = self._open_sql_server_maintenance_connection(database="master")
        database_identifier = self._quote_sql_server_identifier(expected_database)
        try:
            header_statement = (
                f"RESTORE HEADERONLY FROM DISK = {self._quote_sql_server_literal(backup_path_str)}"
            )
            header_row, header_columns = self._execute_sql_server_header(
                raw_connection,
                header_statement,
            )
            if not header_row:
                raise DatabaseOperationError(
                    "SQL Server .bak 恢复校验失败：RESTORE HEADERONLY 未返回备份头信息。"
                )

            backup_database = ""
            if "DatabaseName" in header_columns:
                backup_database = str(
                    header_row[header_columns.index("DatabaseName")] or ""
                ).strip()

            file_rows, file_columns = self._execute_sql_server_rows(
                raw_connection,
                "RESTORE FILELISTONLY FROM DISK = "
                f"{self._quote_sql_server_literal(backup_path_str)}",
            )
            move_clauses = self._build_restore_move_clauses(
                raw_connection=raw_connection,
                database_name=expected_database,
                file_rows=file_rows,
                file_columns=file_columns,
            )
            restore_options = ["REPLACE", "RECOVERY", "CHECKSUM", *move_clauses]
            restore_statement = (
                f"RESTORE DATABASE {database_identifier} "
                f"FROM DISK = {self._quote_sql_server_literal(backup_path_str)} "
                f"WITH {', '.join(restore_options)}"
            )

            self._execute_sql_server_statement(
                raw_connection,
                f"ALTER DATABASE {database_identifier} SET SINGLE_USER WITH ROLLBACK IMMEDIATE",
            )
            try:
                self._execute_sql_server_statement(raw_connection, restore_statement)
            finally:
                self._execute_sql_server_statement(
                    raw_connection,
                    f"ALTER DATABASE {database_identifier} SET MULTI_USER",
                )
        finally:
            raw_connection.close()

        return {
            "database": expected_database,
            "backupDatabase": backup_database or None,
            "fileCount": len(file_rows),
            "moveCount": len(move_clauses),
            "verificationMethod": "RESTORE HEADERONLY + FILELISTONLY + RESTORE WITH CHECKSUM",
        }

    def _build_restore_move_clauses(
        self,
        *,
        raw_connection,
        database_name: str,
        file_rows: list[object],
        file_columns: list[str],
    ) -> list[str]:
        if not file_rows or "LogicalName" not in file_columns or "Type" not in file_columns:
            return []

        current_files = self._fetch_current_database_files(raw_connection, database_name)
        if not current_files:
            return []

        logical_index = file_columns.index("LogicalName")
        type_index = file_columns.index("Type")
        move_clauses: list[str] = []
        for row in file_rows:
            logical_name = str(row[logical_index] or "").strip()
            file_type = str(row[type_index] or "").strip().upper()
            targets = current_files.get(file_type) or []
            if not logical_name or not targets:
                continue
            target_path = targets.pop(0)
            move_clauses.append(
                "MOVE "
                f"{self._quote_sql_server_literal(logical_name)} "
                f"TO {self._quote_sql_server_literal(target_path)}"
            )
        return move_clauses

    def _fetch_current_database_files(
        self,
        raw_connection,
        database_name: str,
    ) -> dict[str, list[str]]:
        rows, columns = self._execute_sql_server_rows(
            raw_connection,
            """
SELECT type, physical_name
FROM sys.master_files
WHERE database_id = DB_ID(N'{database_name}')
ORDER BY file_id
""".strip().format(database_name=database_name.replace("'", "''")),
        )
        if "type" not in columns or "physical_name" not in columns:
            return {}
        type_index = columns.index("type")
        path_index = columns.index("physical_name")
        files: dict[str, list[str]] = {"D": [], "L": []}
        for row in rows:
            raw_type = row[type_index]
            file_type = "L" if str(raw_type) == "1" else "D"
            path = str(row[path_index] or "").strip()
            if path:
                files.setdefault(file_type, []).append(path)
        return files

    def _close_application_database_connections(self) -> None:
        session = g.pop("db_session", None)
        if session is not None:
            session.close()
        elif self.session is not None:
            self.session.close()
        engine = current_app.extensions.get("db_engine")
        if engine is not None:
            engine.dispose()

    def _rebuild_application_database_connections(
        self,
        *,
        actor_id: str,
        reason: str | None,
    ) -> dict[str, object]:
        checked_at = format_audit_display(datetime.utcnow())
        result: dict[str, object]
        try:
            engine = current_app.extensions.get("db_engine")
            if engine is not None:
                engine.dispose()
            session_factory = current_app.extensions["db_session_factory"]
            probe_session = session_factory()
            try:
                probe_session.execute(text("SELECT 1"))
            finally:
                probe_session.close()
            result = {
                "status": "rebuilt",
                "checkedAt": checked_at,
                "message": "数据库连接池已重建并通过 SELECT 1 探测。",
            }
        except Exception as exc:
            result = {
                "status": "failed",
                "checkedAt": checked_at,
                "message": f"数据库连接重建失败：{exc}",
            }

        self._record_audit_event(
            actor_id=actor_id,
            operation_type="system.restore.connection_rebuild",
            message=(
                "数据库连接重建成功。"
                if result["status"] == "rebuilt"
                else "数据库连接重建失败。"
            ),
            metadata={
                "reason": reason,
                "connection_rebuild": result,
            },
        )
        if result["status"] != "rebuilt":
            raise DatabaseOperationError(str(result["message"]))
        return result

    def _record_restore_log(
        self,
        *,
        actor_id: str,
        status: str,
        stage: str,
        backup_path: str,
        reason: str | None,
        message: str,
        safety_backup: Mapping[str, object] | None = None,
        connection_rebuild: Mapping[str, object] | None = None,
        restore_metadata: Mapping[str, object] | None = None,
        restored_at: str | None = None,
        error: str | None = None,
    ) -> None:
        metadata = {
            "status": status,
            "stage": stage,
            "backup_path": backup_path,
            "reason": reason,
            "safety_backup": self._normalize_backup_log_metadata(safety_backup)
            if safety_backup
            else None,
            "connection_rebuild": dict(connection_rebuild) if connection_rebuild else None,
            "restore_metadata": dict(restore_metadata) if restore_metadata else None,
            "restored_at": restored_at,
        }
        if error:
            metadata["error"] = error

        self._record_audit_event(
            actor_id=actor_id,
            operation_type="system.restore",
            message=message,
            metadata=metadata,
        )

    @staticmethod
    def _normalize_backup_log_metadata(
        result: Mapping[str, object],
    ) -> dict[str, object]:
        return {
            "status": result.get("status"),
            "backup_path": result.get("backupPath") or result.get("backup_path"),
            "backup_file_name": result.get("backupFileName")
            or result.get("backup_file_name"),
            "generated_at": result.get("generatedAt") or result.get("generated_at"),
            "database": result.get("database"),
            "reason": result.get("reason"),
            "backup_directory_source": result.get("backupDirectorySource")
            or result.get("backup_directory_source"),
            "verification_method": result.get("verificationMethod")
            or result.get("verification_method"),
            "message": result.get("message"),
        }

    def _record_audit_event(
        self,
        *,
        actor_id: str,
        operation_type: str,
        message: str,
        metadata: Mapping[str, object],
    ) -> None:
        session_factory = current_app.extensions.get("db_session_factory")
        if session_factory is not None:
            with UnitOfWork(session_factory=session_factory) as uow:
                uow.audit_logs.record(
                    actor_id=actor_id,
                    operation_type=operation_type,
                    message=message,
                    metadata=dict(metadata),
                )
            return

        with UnitOfWork.from_session(self.session) as uow:
            uow.audit_logs.record(
                actor_id=actor_id,
                operation_type=operation_type,
                message=message,
                metadata=dict(metadata),
            )

    @staticmethod
    def _quote_sql_server_identifier(value: str) -> str:
        return f"[{value.replace(']', ']]')}]"

    @staticmethod
    def _quote_sql_server_literal(value: str) -> str:
        return "N'" + value.replace("'", "''") + "'"

    @staticmethod
    def _format_backup_failure_message(error: Exception, backup_dir_source: str) -> str:
        raw = str(error)
        if raw.startswith("SQL Server .bak 备份校验失败："):
            return raw
        if "3021" in raw or "不能在事务内部执行备份或还原操作" in raw:
            return (
                "SQL Server .bak 备份失败：SQL Server 将当前连接识别为事务内连接，"
                "无法执行 BACKUP DATABASE。系统现已改为专用 autocommit 维护连接，"
                "请重新尝试。"
            )
        if "RESTORE HEADERONLY" in raw or "VERIFYONLY" in raw:
            return f"SQL Server .bak 备份校验失败：{error}"
        if "系统找不到指定的文件" in raw or "cannot find the file specified" in raw.lower():
            return (
                "SQL Server .bak 备份校验失败：目标目录中没有找到可读取的备份文件。"
                "请检查 SQL Server 服务账号是否真的写入了该目录。"
            )
        if "3201" in raw or "拒绝访问" in raw or "Access is denied" in raw:
            if backup_dir_source == "app_export":
                return (
                    "SQL Server .bak 备份失败：当前实例对应用 EXPORT_DIR 没有写权限。"
                    "请改用 SQL Server 实例默认备份目录，或在配置中设置 "
                    "SQL_SERVER_BACKUP_DIR 指向 SQL Server 服务账号可写的目录。"
                )
            return (
                "SQL Server .bak 备份失败：目标备份目录对 SQL Server 服务账号不可写。"
                "请检查 SQL_SERVER_BACKUP_DIR 或实例默认备份目录的 NTFS 权限。"
            )
        return f"SQL Server .bak 备份失败：{error}"

    @staticmethod
    def _format_restore_failure_message(error: Exception) -> str:
        raw = str(error)
        if raw.startswith("SQL Server .bak 恢复"):
            return raw
        if "SINGLE_USER" in raw or "ROLLBACK IMMEDIATE" in raw:
            return f"SQL Server .bak 恢复失败：无法取得数据库独占访问。{error}"
        if "RESTORE HEADERONLY" in raw or "FILELISTONLY" in raw:
            return f"SQL Server .bak 恢复校验失败：{error}"
        if "3201" in raw or "cannot open backup device" in raw.lower() or "拒绝访问" in raw:
            return (
                "SQL Server .bak 恢复失败：SQL Server 服务账号无法读取该备份文件。"
                "请确认上传文件保存目录或服务器路径对 SQL Server 可读。"
            )
        if "当前数据库连接不是 SQL Server" in raw:
            return raw
        return f"SQL Server .bak 恢复失败：{error}"

    @staticmethod
    def _truthy(value: object) -> bool:
        if isinstance(value, bool):
            return value
        return str(value or "").strip().lower() in {"1", "true", "yes", "on", "确认", "confirmed"}

    @staticmethod
    def _execute_sql_server_scalar(raw_connection, statement: str) -> object | None:
        cursor = raw_connection.cursor()
        try:
            cursor.execute(statement)
            row = cursor.fetchone()
            value = row[0] if row else None
            SystemService._drain_sql_server_cursor(cursor)
            return value
        finally:
            cursor.close()

    @staticmethod
    def _execute_sql_server_statement(raw_connection, statement: str) -> None:
        cursor = raw_connection.cursor()
        try:
            cursor.execute(statement)
            SystemService._drain_sql_server_cursor(cursor)
        finally:
            cursor.close()

    @staticmethod
    def _execute_sql_server_header(
        raw_connection,
        statement: str,
    ) -> tuple[object | None, list[str]]:
        cursor = raw_connection.cursor()
        try:
            cursor.execute(statement)
            columns = [str(column[0]) for column in cursor.description or []]
            row = cursor.fetchone()
            SystemService._drain_sql_server_cursor(cursor)
            return row, columns
        finally:
            cursor.close()

    @staticmethod
    def _execute_sql_server_rows(raw_connection, statement: str) -> tuple[list[object], list[str]]:
        cursor = raw_connection.cursor()
        try:
            cursor.execute(statement)
            columns = [str(column[0]) for column in cursor.description or []]
            rows = list(cursor.fetchall()) if cursor.description is not None else []
            SystemService._drain_sql_server_cursor(cursor)
            return rows, columns
        finally:
            cursor.close()

    @staticmethod
    def _drain_sql_server_cursor(cursor) -> None:
        while True:
            try:
                if cursor.description is not None:
                    cursor.fetchall()
            except Exception:
                pass
            try:
                has_more = cursor.nextset()
            except Exception:
                break
            if not has_more:
                break

    @staticmethod
    def _serialize_log(log: SystemLog, *, export: bool = False) -> dict[str, object]:
        parsed = SystemService._parse_log(log.operation_description)
        time_formatter = format_audit_export if export else format_audit_display
        return {
            "logId": log.log_id,
            "staffId": log.staff_id,
            "operationType": log.operation_type,
            "operationTypeLabel": OPERATION_TYPE_LABELS.get(log.operation_type, log.operation_type),
            "message": parsed.get("message") or log.operation_description,
            "metadata": parsed.get("metadata", {}),
            "operationTime": time_formatter(log.operation_time),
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

    def _parse_log_filters(self, payload: Mapping[str, object]) -> dict[str, object]:
        return {
            "operation_type": (
                str(payload.get("operation_type") or payload.get("operationType") or "").strip()
                or None
            ),
            "staff_id": str(payload.get("staff_id") or payload.get("staffId") or "").strip()
            or None,
            "start": self._parse_datetime(payload.get("start"), field_name="start", is_end=False),
            "end": self._parse_datetime(payload.get("end"), field_name="end", is_end=True),
        }

    @staticmethod
    def _build_log_filter_query(
        *,
        operation_type: str | None,
        staff_id: str | None,
        start: datetime | None,
        end: datetime | None,
    ) -> dict[str, str]:
        query: dict[str, str] = {}
        if operation_type:
            query["operation_type"] = operation_type
        if staff_id:
            query["staff_id"] = staff_id
        start_value = SystemService._format_datetime_query_value(start, is_end=False)
        end_value = SystemService._format_datetime_query_value(end, is_end=True)
        if start_value:
            query["start"] = start_value
        if end_value:
            query["end"] = end_value
        return query

    @staticmethod
    def _format_datetime_query_value(value: datetime | None, *, is_end: bool) -> str | None:
        if value is None:
            return None
        if not is_end and value.time() == time.min:
            return value.date().isoformat()
        if is_end:
            if value.time() == time.max:
                return value.date().isoformat()
            if value.time() == time.min:
                return (value - timedelta(days=1)).date().isoformat()
        return value.isoformat(timespec="seconds")

    @staticmethod
    def _parse_datetime(raw_value: object, *, field_name: str, is_end: bool) -> datetime | None:
        return SalesQueryService.parse_datetime_filter(
            raw_value,
            field_name=field_name,
            is_end=is_end,
        )

    @staticmethod
    def _parse_positive_int(raw_value: object, *, default: int) -> int:
        if raw_value in (None, ""):
            return default
        try:
            parsed = int(raw_value)
        except (TypeError, ValueError) as exc:
            raise ValidationError("分页参数不正确。") from exc
        if parsed < 1:
            raise ValidationError("分页参数不正确。")
        return parsed
