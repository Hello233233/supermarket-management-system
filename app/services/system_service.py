"""System log, backup, and restore workflows."""

from __future__ import annotations

import json
from collections.abc import Mapping
from datetime import date, datetime, time
from io import BytesIO
from math import ceil
from pathlib import Path

from flask import current_app
from openpyxl import Workbook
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
    "system.backup": "创建系统备份",
    "system.restore": "登记系统恢复",
    "void.approve": "批准作废申请",
    "void.reject": "驳回作废申请",
    "void.request": "提交作废申请",
    "void.pending_review": "作废申请进入待审",
}


class SystemService:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.system = SystemRepository(session)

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
            serialized = self._serialize_log(log)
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
                message="已生成系统备份清单。",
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
            raise ValidationError("备份路径不能为空。")
        path = Path(backup_path)
        if not path.exists():
            raise NotFoundError(f"未找到备份文件 {backup_path}。")
        reason = str(payload.get("reason") or "").strip() or None
        manifest = json.loads(path.read_text(encoding="utf-8"))

        with UnitOfWork.from_session(self.session) as uow:
            uow.audit_logs.record(
                actor_id=actor_id,
                operation_type="system.restore",
                message="已登记系统恢复操作。",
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
            "operationTypeLabel": OPERATION_TYPE_LABELS.get(log.operation_type, log.operation_type),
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
        if (not is_end and value.time() == time.min) or (is_end and value.time() == time.max):
            return value.date().isoformat()
        return value.isoformat(timespec="seconds")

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
            field_labels = {"start": "开始时间", "end": "结束时间"}
            label = field_labels.get(field_name, field_name)
            raise ValidationError(f"{label}格式不正确。") from exc
        return datetime.combine(parsed_date, time.max if is_end else time.min)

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
