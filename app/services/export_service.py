"""Excel export workflows for reports."""

from __future__ import annotations

from datetime import datetime
from io import BytesIO

from openpyxl import Workbook
from sqlalchemy.orm import Session

from app.services.alert_service import AlertService
from app.services.report_service import ReportService
from app.utils.errors import ValidationError


class ExportService:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.reports = ReportService(session)

    def export(self, report_type: str, payload) -> tuple[BytesIO, str]:
        normalized = report_type.strip().lower()
        if normalized == "sales":
            report = self.reports.sales_report(payload, paginate=False)
        elif normalized == "inventory":
            report = self.reports.inventory_report(payload, paginate=False)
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

        filename = f"{normalized}-report-{datetime.utcnow():%Y%m%d%H%M%S}.xlsx"
        stream = BytesIO()
        workbook.save(stream)
        stream.seek(0)
        return stream, filename

    def export_alerts(self, payload) -> tuple[BytesIO, str]:
        report = AlertService(self.session).list_alerts(payload, paginate=False)

        workbook = Workbook()
        summary_sheet = workbook.active
        summary_sheet.title = "商品预警汇总"
        summary_sheet.append(
            [
                "商品编号",
                "商品名称",
                "供应商",
                "仓库库存总和",
                "货架库存总和",
                "总库存",
                "阈值",
                "预警类型",
                "严重程度",
                "到期风险批次数",
                "最近到期日",
                "最近到期批次号",
                "临期仓库数量",
                "临期货架数量",
                "过期仓库数量",
                "过期货架数量",
                "处理建议",
            ]
        )
        for alert in report["alerts"]:
            risk_summary = alert["expiryRiskSummary"]
            summary_sheet.append(
                [
                    alert["productId"],
                    alert["productName"],
                    alert["supplierName"],
                    alert["warehouseStockTotal"],
                    alert["shelfStockTotal"],
                    alert["totalStock"],
                    alert["threshold"],
                    alert["categoryLabel"],
                    alert["severityLabel"],
                    alert["expiryRiskCount"],
                    alert["nearestExpiryDate"],
                    alert["nearestExpiryBatchId"],
                    risk_summary["nearExpiryWarehouseStock"],
                    risk_summary["nearExpiryShelfStock"],
                    risk_summary["expiredWarehouseStock"],
                    risk_summary["expiredShelfStock"],
                    alert["recommendation"],
                ]
            )

        detail_sheet = workbook.create_sheet("到期批次明细")
        detail_sheet.append(
            [
                "商品编号",
                "商品名称",
                "批次号",
                "仓库库存",
                "货架库存",
                "货位",
                "到期日",
                "剩余天数",
                "建议操作",
            ]
        )
        for alert in report["alerts"]:
            for batch in alert["expiryRiskBatches"]:
                detail_sheet.append(
                    [
                        alert["productId"],
                        alert["productName"],
                        batch["batchId"],
                        batch["warehouseStock"],
                        batch["shelfStock"],
                        batch["shelfLocation"],
                        batch["expiryDate"],
                        batch["daysToExpiry"],
                        batch["recommendedAction"],
                    ]
                )

        filename = f"alerts-{datetime.utcnow():%Y%m%d%H%M%S}.xlsx"
        stream = BytesIO()
        workbook.save(stream)
        stream.seek(0)
        return stream, filename
