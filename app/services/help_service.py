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

MODULE_DISPLAY_NAMES: dict[str, str] = {
    "dashboard": "仪表盘",
    "staff.list": "员工管理",
    "staff.form": "员工表单",
    "suppliers.list": "供应商管理",
    "suppliers.form": "供应商表单",
    "products.list": "商品与批次",
    "products.form": "商品表单",
    "products.batch.form": "批次表单",
    "members.list": "会员管理",
    "members.form": "会员表单",
    "pos.index": "收银台",
    "pos.checkout_result": "结账结果",
    "sales.list": "销售订单",
    "sales.detail": "订单详情",
    "inventory.inbound": "入库登记",
    "inventory.scrap": "库存报废",
    "inventory.shelf": "货架管理",
    "inventory.shelf.edit": "批次货架作业",
    "reports.alerts": "库存预警",
    "reports.traceability_lookup": "批次追溯查询",
    "reports.traceability": "批次追溯",
    "reports.sales": "销售报表",
    "reports.inventory": "库存报表",
    "promotions.list": "促销策略管理",
    "promotions.detail": "促销策略详情",
    "promotions.form": "促销策略表单",
    "system.logs": "系统日志",
    "system.database_maintenance": "数据库维护",
}

DEFAULT_HELP: dict[str, dict[str, str]] = {
    "dashboard": {
        "title": "仪表盘",
        "content": (
            "本页用途\n"
            "查看超市运营的关键指标汇总，包括销售概况、库存状态和快捷入口。\n\n"
            "常用操作\n"
            "· 点击快捷入口卡片可快速跳转到对应功能页面\n"
            "· 通过指标卡片了解当日销售和库存概况\n\n"
            "相关页面\n"
            "· 销售报表 · 库存报表 · 库存预警"
        ),
    },
    "staff.list": {
        "title": "员工管理",
        "content": (
            "本页用途\n"
            "维护员工账号，管理角色权限和在职状态。\n\n"
            "常用操作\n"
            "· 筛选：点击状态按钮（全部/在职/离职）筛选员工\n"
            "· 新增：点击右上角「新增员工」按钮\n"
            "· 编辑：点击表格右侧「编辑」按钮\n\n"
            "注意事项\n"
            "· 离职员工不可登录系统\n"
            "· 不能删除自己当前登录的账号"
        ),
    },
    "suppliers.list": {
        "title": "供应商管理",
        "content": (
            "本页用途\n"
            "维护供应商主数据，查看公司信息、联系方式和启停状态。\n\n"
            "常用操作\n"
            "· 搜索：通过搜索框按编号、公司名称、联系人或电话搜索\n"
            "· 筛选：点击状态按钮按启用/停用筛选\n"
            "· 新增：点击右上角「新增供应商」按钮\n\n"
            "注意事项\n"
            "· 供应商通过停用替代物理删除，保留历史关联数据"
        ),
    },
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

class HelpService:
    def __init__(self, session: Session) -> None:
        self.system = SystemRepository(session)

    @staticmethod
    def resolve_module_name(endpoint: str | None) -> str | None:
        if endpoint is None:
            return None
        return HELP_MODULE_BY_ENDPOINT.get(endpoint)

    def _missing_help_doc(self, module_name: str) -> dict[str, str]:
        display_name = MODULE_DISPLAY_NAMES.get(module_name, module_name)
        return {
            "title": display_name,
            "content": (
                f"本页用途\n"
                f"当前为「{display_name}」功能页面。\n\n"
                f"常用操作\n"
                f"· 请使用页面提供的筛选、搜索和操作按钮完成工作\n\n"
                f"注意事项\n"
                f"· 请按页面职责完成操作\n"
                f"· 如有疑问请联系管理员\n\n"
                f"相关页面\n"
                f"· 仪表盘"
            ),
        }

    def get_help(self, module_name: str, *, role: StaffRole) -> dict[str, object]:
        normalized = module_name.strip().lower()
        document = self.system.get_help_doc(normalized)
        fallback = DEFAULT_HELP.get(normalized) or self._missing_help_doc(normalized)
        has_sql_help_doc = document is not None
        title = document.help_title if has_sql_help_doc else fallback["title"]
        content = document.help_content if has_sql_help_doc else fallback["content"]
        display_name = MODULE_DISPLAY_NAMES.get(normalized, title)
        return {
            "moduleName": normalized,
            "title": title,
            "displayName": display_name,
            "content": content,
            "hasSqlHelpDoc": has_sql_help_doc,
            "coverageStatus": "covered" if has_sql_help_doc else "missing",
            "role": role.name.lower(),
            "missingModuleName": normalized if not has_sql_help_doc else "",
        }
