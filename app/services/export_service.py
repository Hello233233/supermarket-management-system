"""Excel export workflows for reports."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from flask import current_app
from openpyxl import Workbook
from sqlalchemy.orm import Session

from app.services.report_service import ReportService
from app.utils.errors import ValidationError


class ExportService:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.reports = ReportService(session)

    def export(self, report_type: str, payload) -> str:
        normalized = report_type.strip().lower()
        if normalized == "sales":
            report = self.reports.sales_report(payload)
        elif normalized == "inventory":
            report = self.reports.inventory_report(payload)
        else:
            raise ValidationError("报表类型只能是销售报表或库存报表。")

        workbook = Workbook()
        summary_sheet = workbook.active
        summary_sheet.title = "汇总"
        summary_sheet.append(["指标", "数值"])
        for key, value in report["summary"].items():
            summary_sheet.append([key, value])

        details_sheet = workbook.create_sheet("明细")
        if normalized == "sales":
            details_sheet.append(
                [
                    "订单号",
                    "交易时间",
                    "员工",
                    "状态",
                    "原始金额",
                    "实收金额",
                    "是否计入销售",
                ]
            )
            for order in report["orders"]:
                details_sheet.append(
                    [
                        order["orderId"],
                        order["transactionTime"],
                        order["staffName"],
                        order["orderStatus"]["label"],
                        order["totalAmount"],
                        order["actualAmount"],
                        "是" if order["countedInSales"] else "否",
                    ]
                )
        else:
            details_sheet.append(
                [
                    "批次号",
                    "商品",
                    "供应商",
                    "仓库库存",
                    "货架库存",
                    "到期日期",
                    "状态",
                ]
            )
            for batch in report["batches"]:
                details_sheet.append(
                    [
                        batch["batchId"],
                        batch["productName"],
                        batch["supplierName"],
                        batch["warehouseStock"],
                        batch["shelfStock"],
                        batch["expiryDate"],
                        batch["sellableState"],
                    ]
                )

        export_dir = Path(current_app.config["EXPORT_DIR"])
        export_dir.mkdir(parents=True, exist_ok=True)
        filename = f"{normalized}-report-{datetime.utcnow():%Y%m%d%H%M%S}.xlsx"
        path = export_dir / filename
        workbook.save(path)
        return str(path)
