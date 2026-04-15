"""Role-sensitive help content delivery."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.models.enums import StaffRole
from app.repositories.system_repository import SystemRepository

DEFAULT_HELP: dict[str, dict[str, str]] = {
    "reports": {
        "title": "报表与分析",
        "content": (
            "在报表区域查看销售汇总、库存余额、导出 Excel 文件，"
            "并确认已作废订单是否已从有效销售口径中剔除。"
        ),
    },
    "promotions": {
        "title": "促销策略管理",
        "content": (
            "可创建按时间生效的商品促销、会员等级促销或整单门槛促销。"
            "请保持执行顺序稳定：商品促销、会员折扣、整单满减。"
        ),
    },
    "system": {
        "title": "系统监督",
        "content": (
            "可在系统监督中筛选审计日志、生成备份清单，"
            "并登记恢复演练记录，满足留痕要求。"
        ),
    },
}

ROLE_GUIDANCE: dict[StaffRole, dict[str, str]] = {
    StaffRole.ADMIN: {
        "reports": (
            "管理员可以查看所有报表、检查日志，并执行备份或恢复演练。"
        ),
        "promotions": (
            "当财务需要业务支持时，管理员可以创建或调整促销策略。"
        ),
        "system": (
            "只有管理员可以创建备份并登记恢复操作。"
        ),
    },
    StaffRole.FINANCE: {
        "reports": (
            "财务应通过销售报表核对实收净额，并确认作废订单已被剔除。"
        ),
        "promotions": (
            "财务可以维护促销策略的生效时间，并核对优惠结构是否正确。"
        ),
        "system": (
            "财务可以审计日志和导出留痕资料，但不能触发备份或恢复。"
        ),
    },
    StaffRole.WAREHOUSE: {
        "reports": (
            "仓库人员在补货前应重点查看库存报表、预警和批次追溯。"
        ),
        "promotions": (
            "仓库人员可通过动销和临期分析间接了解当前生效促销。"
        ),
        "system": (
            "仓库人员可以查看帮助内容，但不能访问系统监督路由。"
        ),
    },
    StaffRole.CASHIER: {
        "reports": (
            "收银员可通过生效促销和订单结果了解优惠效果，而非财务报表。"
        ),
        "promotions": (
            "收银员只能查看会影响结账行为的当前促销。"
        ),
        "system": (
            "收银员可以查看上下文帮助，但不能访问管理类监督功能。"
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
                "title": f"{normalized.title()} 帮助",
                "content": (
                    "已登录员工可以查看该模块的上下文帮助。"
                ),
            },
        )
        title = document.help_title if document is not None else default["title"]
        content = document.help_content if document is not None else default["content"]
        role_guidance = ROLE_GUIDANCE[role].get(
            normalized,
            (
                f"{role.label}可查看 {normalized} 模块的帮助面板。"
            ),
        )
        return {
            "moduleName": normalized,
            "title": title,
            "content": content,
            "role": role.name.lower(),
            "role_label": role.label,
            "roleGuidance": role_guidance,
        }
