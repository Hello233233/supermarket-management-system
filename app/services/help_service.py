"""Role-sensitive help content delivery."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.models.enums import StaffRole
from app.repositories.system_repository import SystemRepository

HELP_MODULE_BY_ENDPOINT: dict[str, str] = {
    "dashboard": "dashboard",
    "staff.list_staff": "staff.list",
    "staff.new_staff": "staff.form",
    "staff.edit_staff": "staff.form",
    "staff.create_staff": "staff.form",
    "staff.update_staff": "staff.form",
    "suppliers.list_suppliers": "suppliers.list",
    "suppliers.new_supplier": "suppliers.form",
    "suppliers.edit_supplier": "suppliers.form",
    "suppliers.create_supplier": "suppliers.form",
    "suppliers.update_supplier": "suppliers.form",
    "products.list_products": "products.list",
    "products.new_product": "products.form",
    "products.edit_product": "products.form",
    "products.create_product": "products.form",
    "products.update_product": "products.form",
    "products.new_batch": "products.batch.form",
    "products.edit_batch": "products.batch.form",
    "products.create_batch": "products.batch.form",
    "products.update_batch": "products.batch.form",
    "members.list_members": "members.list",
    "members.new_member": "members.form",
    "members.edit_member": "members.form",
    "members.create_member": "members.form",
    "members.update_member": "members.form",
    "pos.pos_page": "pos.index",
    "pos.checkout_result": "pos.checkout_result",
    "sales.list_sales": "sales.list",
    "sales.sales_detail": "sales.detail",
    "inventory.inbound_page": "inventory.inbound",
    "inventory.scrap_page": "inventory.scrap",
    "inventory.shelf_page": "inventory.shelf",
    "inventory.edit_shelf_batch": "inventory.shelf.edit",
    "reports.alerts": "reports.alerts",
    "reports.traceability_lookup": "reports.traceability_lookup",
    "reports.traceability": "reports.traceability",
    "reports.sales_report": "reports.sales",
    "reports.inventory_report": "reports.inventory",
    "promotions.list_promotions": "promotions.list",
    "promotions.new_promotion": "promotions.form",
    "promotions.promotion_detail": "promotions.detail",
    "promotions.edit_promotion": "promotions.form",
    "promotions.create_promotion": "promotions.form",
    "promotions.update_promotion": "promotions.form",
    "system.system_logs": "system.logs",
    "system.database_maintenance": "system.database_maintenance",
}

DEFAULT_HELP: dict[str, dict[str, str]] = {
    "reports": {
        "title": "报表与分析",
        "content": (
            "在报表区域查看销售汇总、库存余额、导出 Excel 文件，"
            "并确认已作废订单是否已从有效销售口径中剔除。"
        ),
    },
    "reports.alerts": {
        "title": "库存预警",
        "content": (
            "库存预警页面为紧凑摘要，按商品汇总展示仓库库存、货架库存、总库存、阈值、"
            "预警类型和处理建议。普通低库存预警只作为商品级处理提醒；"
            "临期或过期批次会提供批次级追溯、去下架和去报废入口。"
            "临期和过期数量按仓库/货架拆分展示，Excel 导出保留完整风险数量字段；"
            "管理员和仓库员可通过独立 alerts/export 导出 Excel，"
            "包含商品预警汇总和到期批次明细两个工作表。"
        ),
    },
    "promotions": {
        "title": "促销策略管理",
        "content": (
            "可创建按时间生效的商品促销、会员等级促销或整单门槛促销。"
            "请保持执行顺序稳定：商品促销、会员折扣、整单满减。"
        ),
    },
    "promotions.list": {
        "title": "促销策略列表",
        "content": (
            "促销策略列表用于搜索和核对策略编号、名称、优惠类型、商品范围、"
            "会员等级、生效时间和启停状态。"
        ),
    },
    "promotions.detail": {
        "title": "促销策略详情",
        "content": (
            "促销策略详情集中展示单条策略的完整字段。进入编辑前，"
            "请先核对适用范围、优惠值和有效期。"
        ),
    },
    "promotions.form": {
        "title": "促销策略表单",
        "content": (
            "促销策略表单用于新增或编辑折扣、满减和买赠规则。"
            "非法商品、会员等级、时间区间或优惠值不会写入策略。"
        ),
    },
    "products.batch.form": {
        "title": "批次表单",
        "content": (
            "批次表单用于为已有商品新增批次主数据，或编辑已有批次。"
            "新增批次时库存默认为 0，真实到货数量必须通过入库登记增加。"
            "编辑批次时批次号只读不可修改，库存和当前货位只读展示，货位变更必须通过货架管理完成。"
        ),
    },
    "inventory.shelf": {
        "title": "货架管理",
        "content": (
            "货架管理用于按批次、商品、货位和可售状态筛选库存批次。"
            "请选择批次进入专用作业页后再执行上架、转移或下架。"
        ),
    },
    "inventory.shelf.edit": {
        "title": "批次货架作业",
        "content": (
            "批次货架作业页用于处理单个批次的上架、货架转移、"
            "下架和暂存不可售。页面先展示仓库库存、货架库存、当前货位和到期日；"
            "当前库存会决定动作是否可用，仓库库存为 0 时不能上架，"
            "货架库存为 0 时不能转移或下架。货架转移会移动当前完整货架库存位置，"
            "提交成功或校验失败都会留在当前页显示反馈，并保留结构化库存日志。"
        ),
    },
    "system": {
        "title": "系统监督",
        "content": (
            "可在系统监督中筛选审计日志、导出留痕资料，"
            "并通过独立数据库维护页完成备份和恢复演练。"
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
        "products.batch.form": (
            "管理员可以为已有商品新增批次主数据，或编辑批次的生产日期、到期日期和采购价。库存和货位变更请通过入库和货架操作完成。"
        ),
        "inventory.shelf": (
            "管理员可以筛选全部批次，并进入批次作业页执行或复核货架动作。"
        ),
        "inventory.shelf.edit": (
            "管理员可在批次作业页执行上架、转移、下架和暂存不可售；请核对库存驱动的禁用原因、当前货位预选和页面内反馈，并复核日志责任。"
        ),
        "system": (
            "管理员可审计日志并进入数据库维护页执行备份或恢复演练。"
        ),
        "system.logs": (
            "管理员可以按时间、部分操作员编号和操作类型筛选审计日志，并导出留痕资料。"
        ),
        "system.database_maintenance": (
            "管理员可以在数据库维护页创建备份并执行受控恢复演练。"
        ),
    },
    StaffRole.FINANCE: {
        "reports": (
            "财务应通过销售报表核对实收净额，可用部分员工号或批次号筛选，并确认作废订单已被剔除。"
        ),
        "promotions": (
            "财务可以维护促销策略的生效时间，并核对优惠结构是否正确。"
        ),
        "system": (
            "财务可以审计日志和导出留痕资料，但不能触发备份或恢复。"
        ),
        "system.logs": (
            "财务可以用部分操作员编号筛选和导出审计日志，用于对账、审批和库存动作留痕复核。"
        ),
        "system.database_maintenance": (
            "财务不能执行数据库备份或恢复，应通过系统日志查看相关审计结果。"
        ),
    },
    StaffRole.WAREHOUSE: {
        "reports": (
            "仓库人员在补货前应重点查看库存报表、预警和批次追溯。"
        ),
        "promotions": (
            "仓库人员可通过动销和临期分析间接了解当前生效促销。"
        ),
        "products.batch.form": (
            "仓库人员可以为已有商品新增批次主数据，并维护批次的生产日期、到期日期和采购价。入库数量和货位变更必须通过入库登记和货架作业完成。"
        ),
        "inventory.shelf": (
            "仓库人员应先在货架管理列表筛选目标批次，再进入批次作业页处理库存。"
        ),
        "inventory.shelf.edit": (
            "仓库人员在批次作业页执行动作前，应核对仓库库存、货架库存、货位和到期日；不可用动作会显示原因，提交后请在当前页确认成功或错误反馈。"
        ),
        "system": (
            "仓库人员可以查看帮助内容，但不能访问系统监督路由。"
        ),
        "system.logs": (
            "仓库人员不能访问系统日志页，应通过库存与追溯页面完成日常核对。"
        ),
        "system.database_maintenance": (
            "仓库人员不能访问数据库维护页。"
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
        "system.logs": (
            "收银员不能访问系统日志页，应在销售订单和小票页面核对业务结果。"
        ),
        "system.database_maintenance": (
            "收银员不能访问数据库维护页。"
        ),
    },
}


class HelpService:
    def __init__(self, session: Session) -> None:
        self.system = SystemRepository(session)

    @staticmethod
    def resolve_module_name(endpoint: str | None) -> str | None:
        if endpoint is None:
            return None
        return HELP_MODULE_BY_ENDPOINT.get(endpoint)

    def _missing_help_doc(self, module_name: str) -> dict[str, str]:
        return {
            "title": "此页面帮助尚未初始化",
            "content": (
                "帮助内容尚未初始化。请先按照页面标题和当前角色提示完成操作；"
                "如需详细说明，请联系管理员补充在线帮助资料。"
            ),
        }

    def _role_guidance(self, module_name: str, role: StaffRole) -> str:
        if module_name in ROLE_GUIDANCE[role]:
            return ROLE_GUIDANCE[role][module_name]

        category = module_name.split(".", maxsplit=1)[0]
        if category in ROLE_GUIDANCE[role]:
            return ROLE_GUIDANCE[role][category]

        return f"{role.label}可查看 {module_name} 页面帮助；请按页面职责完成操作并保留必要证据。"

    def get_help(self, module_name: str, *, role: StaffRole) -> dict[str, object]:
        normalized = module_name.strip().lower()
        document = self.system.get_help_doc(normalized)
        fallback = DEFAULT_HELP.get(normalized) or self._missing_help_doc(normalized)
        has_sql_help_doc = document is not None
        title = document.help_title if has_sql_help_doc else fallback["title"]
        content = document.help_content if has_sql_help_doc else fallback["content"]
        return {
            "moduleName": normalized,
            "title": title,
            "content": content,
            "hasSqlHelpDoc": has_sql_help_doc,
            "coverageStatus": "covered" if has_sql_help_doc else "missing",
            "role": role.name.lower(),
            "role_label": role.label,
            "roleGuidance": self._role_guidance(normalized, role),
            "missingModuleName": normalized if not has_sql_help_doc else "",
        }
