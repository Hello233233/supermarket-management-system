"""Role-sensitive help content delivery."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.models.enums import StaffRole
from app.repositories.system_repository import SystemRepository

DEFAULT_HELP: dict[str, dict[str, str]] = {
    "reports": {
        "title": "Reporting and Analysis",
        "content": (
            "Use the reports area to review sales totals, inventory balances, export Excel files, "
            "and confirm whether voided orders are excluded from effective sales."
        ),
    },
    "promotions": {
        "title": "Promotion Administration",
        "content": (
            "Create time-bounded product, member-level, or order-threshold promotions. "
            "Keep the execution order stable: product promotion, "
            "member discount, then order reduction."
        ),
    },
    "system": {
        "title": "System Supervision",
        "content": (
            "Use system supervision to filter audit logs, generate backup manifests, "
            "and record restore drills for compliance tracking."
        ),
    },
}

ROLE_GUIDANCE: dict[StaffRole, dict[str, str]] = {
    StaffRole.ADMIN: {
        "reports": (
            "Administrators can review every report, inspect logs, "
            "and perform backup or restore drills."
        ),
        "promotions": (
            "Administrators can create or adjust strategies "
            "when finance needs operational help."
        ),
        "system": (
            "Administrators are the only role allowed to create "
            "backups and record restores."
        ),
    },
    StaffRole.FINANCE: {
        "reports": (
            "Finance should use sales reports to validate net revenue "
            "and confirm voided orders are excluded."
        ),
        "promotions": (
            "Finance can manage strategy validity windows "
            "and verify the resulting discount structure."
        ),
        "system": (
            "Finance can audit logs and exported evidence "
            "but cannot trigger backup or restore operations."
        ),
    },
    StaffRole.WAREHOUSE: {
        "reports": (
            "Warehouse staff should focus on inventory reports, alerts, "
            "and batch traceability before restocking."
        ),
        "promotions": (
            "Warehouse staff can review active promotions indirectly "
            "through sell-through and near-expiry analysis."
        ),
        "system": (
            "Warehouse staff can reference help content "
            "but do not have access to system supervision routes."
        ),
    },
    StaffRole.CASHIER: {
        "reports": (
            "Cashiers can review promotion visibility through active promotions "
            "and order outcomes, not finance reports."
        ),
        "promotions": (
            "Cashiers can only read active promotions "
            "that affect checkout behavior."
        ),
        "system": (
            "Cashiers can access contextual help "
            "but not administrative supervision features."
        ),
    },
}


class HelpService:
    def __init__(self, session: Session) -> None:
        self.system = SystemRepository(session)

    def get_help(self, module_name: str, *, role: StaffRole) -> dict[str, str]:
        normalized = module_name.strip().lower()
        document = self.system.get_help_doc(normalized)
        default = DEFAULT_HELP.get(
            normalized,
            {
                "title": f"{normalized.title()} Help",
                "content": (
                    "Contextual help for this module is available "
                    "to authenticated staff."
                ),
            },
        )
        title = document.help_title if document is not None else default["title"]
        content = document.help_content if document is not None else default["content"]
        role_guidance = ROLE_GUIDANCE[role].get(
            normalized,
            (
                f"{role.label} staff can access this help panel "
                f"for the {normalized} module."
            ),
        )
        return {
            "moduleName": normalized,
            "title": title,
            "content": content,
            "role": role.name.lower(),
            "roleGuidance": role_guidance,
        }
