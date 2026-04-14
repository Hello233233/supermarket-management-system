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
            raise ValidationError("Report type must be either 'sales' or 'inventory'.")

        workbook = Workbook()
        summary_sheet = workbook.active
        summary_sheet.title = "Summary"
        summary_sheet.append(["Metric", "Value"])
        for key, value in report["summary"].items():
            summary_sheet.append([key, value])

        details_sheet = workbook.create_sheet("Details")
        if normalized == "sales":
            details_sheet.append(
                [
                    "Order ID",
                    "Transaction Time",
                    "Staff",
                    "Status",
                    "Total",
                    "Actual",
                    "Counted In Sales",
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
                        "yes" if order["countedInSales"] else "no",
                    ]
                )
        else:
            details_sheet.append(
                [
                    "Batch ID",
                    "Product",
                    "Supplier",
                    "Warehouse Stock",
                    "Shelf Stock",
                    "Expiry Date",
                    "State",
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
