"""Role-aware navigation and dashboard metadata."""

# ruff: noqa: E501

from __future__ import annotations

from datetime import date, datetime, time

from flask import url_for
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.enums import (
    EmploymentStatus,
    OrderStatus,
    RecordStatus,
    StaffRole,
)
from app.models.member import Member
from app.models.order import Order
from app.models.product_batch import ProductBatch
from app.models.promotion import PromotionStrategy
from app.models.staff import Staff

ALL_ROLES = tuple(StaffRole)

ROLE_WORKSPACE = {
    StaffRole.ADMIN: {
        "title": "管理员工作台",
        "summary": "统一维护基础资料，监督跨角色流程，并处理全店级异常情况。",
        "capabilities": [
            "维护员工账号、供应商资料和商品启停状态。",
            "参与库存流转、审批整单作废，并查看系统级操作记录。",
            "在联调或验收时访问各角色页面，完成端到端核查。",
        ],
    },
    StaffRole.CASHIER: {
        "title": "收银工作台",
        "summary": "快速完成结账，在收银台维护会员资料，并提交异常订单供审批。",
        "capabilities": [
            "通过收银台完成按批次结账并查看小票结果。",
            "在结账过程中查询、新增和修改会员资料。",
            "查看销售历史，并在需要时提交整单作废申请。",
        ],
    },
    StaffRole.WAREHOUSE: {
        "title": "仓库工作台",
        "summary": "从入库、上架流转到预警和追溯，持续维护批次库存的准确性。",
        "capabilities": [
            "处理入库、上架、移位、下架和报废等库存动作。",
            "维护商品资料，并在库存操作前核验供应商状态。",
            "跟踪库存预警、库存余额和批次追溯明细。",
        ],
    },
    StaffRole.FINANCE: {
        "title": "财务工作台",
        "summary": "查看促销策略、核对销售与库存报表，并审计关键操作日志。",
        "capabilities": [
            "维护促销策略，并查看当前生效的价格规则。",
            "分析销售和库存报表，并导出财务留痕资料。",
            "核对供应商资料、批次追溯记录和系统日志。",
        ],
    },
}

NAVIGATION_SPEC = (
    {
        "title": "概览",
        "items": (
            {
                "label": "工作台",
                "icon": "reports",
                "endpoint": "dashboard",
                "roles": ALL_ROLES,
                "description": "从角色感知的总览页开始，快速进入日常高频页面。",
                "role_hints": {
                    StaffRole.ADMIN: "从统一入口巡检各模块运行情况。",
                    StaffRole.CASHIER: "快速进入收银、会员与订单复核页面。",
                    StaffRole.WAREHOUSE: "直接打开入库、货架作业、预警和追溯页面。",
                    StaffRole.FINANCE: "无需逐个找路由，直接进入促销、报表与日志。",
                },
                "related_endpoints": {"dashboard", "index"},
            },
        ),
    },
    {
        "title": "基础资料",
        "items": (
            {
                "label": "员工管理",
                "icon": "staff",
                "endpoint": "staff.list_staff",
                "roles": (StaffRole.ADMIN,),
                "description": "维护员工账号、角色权限和在职状态。",
                "role_hints": {
                    StaffRole.ADMIN: "新增员工、调整权限并维护在职状态。",
                },
                "related_endpoints": {
                    "staff.list_staff",
                    "staff.new_staff",
                    "staff.edit_staff",
                    "staff.create_staff",
                    "staff.update_staff",
                },
            },
            {
                "label": "供应商管理",
                "icon": "supplier",
                "endpoint": "suppliers.list_suppliers",
                "roles": (StaffRole.ADMIN, StaffRole.WAREHOUSE, StaffRole.FINANCE),
                "description": "查看采购与分析流程使用的供应商资料和经营状态。",
                "role_hints": {
                    StaffRole.ADMIN: "新增、编辑并停用供应商资料。",
                    StaffRole.WAREHOUSE: "在入库前确认供应商是否可用。",
                    StaffRole.FINANCE: "核对报表和促销关联到的供应商信息。",
                },
                "related_endpoints": {
                    "suppliers.list_suppliers",
                    "suppliers.new_supplier",
                    "suppliers.edit_supplier",
                    "suppliers.create_supplier",
                    "suppliers.update_supplier",
                },
            },
        ),
    },
    {
        "title": "收银业务",
        "items": (
            {
                "label": "收银台",
                "icon": "pos",
                "endpoint": "pos.pos_page",
                "roles": (StaffRole.ADMIN, StaffRole.CASHIER),
                "description": "完成按批次结账、会员绑定和小票确认。",
                "role_hints": {
                    StaffRole.ADMIN: "联调收银流程，或协助前台处理异常。",
                    StaffRole.CASHIER: "添加可售批次、绑定会员并完成结账。",
                },
                "related_endpoints": {
                    "pos.pos_page",
                    "pos.lookup_product",
                    "pos.lookup_batch",
                    "pos.checkout",
                    "pos.checkout_result",
                },
            },
            {
                "label": "会员管理",
                "icon": "members",
                "endpoint": "members.list_members",
                "roles": (StaffRole.ADMIN, StaffRole.CASHIER),
                "description": "维护结账和积分体系使用的会员资料。",
                "role_hints": {
                    StaffRole.ADMIN: "统一维护会员资料并验证删除限制。",
                    StaffRole.CASHIER: "在收银时查询、新建和修改会员资料。",
                },
                "related_endpoints": {
                    "members.list_members",
                    "members.new_member",
                    "members.edit_member",
                    "members.search_member",
                    "members.create_member",
                    "members.update_member",
                },
            },
            {
                "label": "销售订单",
                "icon": "sales",
                "endpoint": "sales.list_sales",
                "roles": (StaffRole.ADMIN, StaffRole.CASHIER, StaffRole.FINANCE),
                "description": "查看订单历史、明细内容和各角色可执行的作废动作。",
                "role_hints": {
                    StaffRole.ADMIN: "审核整单作废申请并执行批准或驳回。",
                    StaffRole.CASHIER: "查看订单明细，并在必要时提交作废申请。",
                    StaffRole.FINANCE: "查询订单历史用于对账，但不改变订单状态。",
                },
                "related_endpoints": {
                    "sales.list_sales",
                    "sales.sales_detail",
                    "sales.request_void",
                    "sales.approve_void",
                    "sales.reject_void",
                },
            },
        ),
    },
    {
        "title": "库存作业",
        "items": (
            {
                "label": "商品与批次",
                "icon": "products",
                "endpoint": "products.list_products",
                "roles": (StaffRole.ADMIN, StaffRole.WAREHOUSE),
                "description": "维护可售商品、批次资料及二维码关联信息。",
                "role_hints": {
                    StaffRole.ADMIN: "统一控制商品启停和批次主数据。",
                    StaffRole.WAREHOUSE: "维护入库、上架和预警流程依赖的批次信息。",
                },
                "related_endpoints": {
                    "products.list_products",
                    "products.new_product",
                    "products.edit_product",
                    "products.create_product",
                    "products.update_product",
                },
            },
            {
                "label": "入库登记",
                "icon": "inbound",
                "endpoint": "inventory.inbound_page",
                "roles": (StaffRole.ADMIN, StaffRole.WAREHOUSE),
                "description": "登记到货入库，并在需要时回滚错误入库记录。",
                "role_hints": {
                    StaffRole.ADMIN: "直接核查并纠正入库操作。",
                    StaffRole.WAREHOUSE: "接收入库、核对批次号并回退误操作。",
                },
                "related_endpoints": {
                    "inventory.inbound_page",
                    "inventory.create_inbound",
                    "inventory.revert_inbound",
                },
            },
            {
                "label": "库存报废",
                "icon": "scrap",
                "endpoint": "inventory.scrap_page",
                "roles": (StaffRole.ADMIN, StaffRole.WAREHOUSE),
                "description": "登记仓库或货架库存的报废原因，并扣减对应批次库存。",
                "role_hints": {
                    StaffRole.ADMIN: "核查并记录需要报废处理的异常库存。",
                    StaffRole.WAREHOUSE: "按批次、位置和数量登记库存报废。",
                },
                "related_endpoints": {
                    "inventory.scrap_page",
                    "inventory.scrap_inventory",
                },
            },
            {
                "label": "货架管理",
                "icon": "shelf",
                "endpoint": "inventory.shelf_page",
                "roles": (StaffRole.ADMIN, StaffRole.WAREHOUSE),
                "description": "在仓库与货架位置之间流转库存，并保持批次级追踪。",
                "role_hints": {
                    StaffRole.ADMIN: "排查货架分配问题并必要时介入处理。",
                    StaffRole.WAREHOUSE: "完成上架、移位和下架等货架作业。",
                },
                "related_endpoints": {
                    "inventory.shelf_page",
                    "inventory.putaway",
                    "inventory.transfer",
                    "inventory.remove_from_shelf",
                },
            },
            {
                "label": "库存预警",
                "icon": "alerts",
                "endpoint": "reports.alerts",
                "roles": (StaffRole.ADMIN, StaffRole.WAREHOUSE),
                "description": "关注低库存、临期和不可售批次等风险状态。",
                "role_hints": {
                    StaffRole.ADMIN: "从全店视角监控库存风险。",
                    StaffRole.WAREHOUSE: "根据实时预警优先处理紧急批次。",
                },
                "related_endpoints": {"reports.alerts"},
            },
            {
                "label": "批次追溯",
                "icon": "traceability",
                "endpoint": "reports.traceability_lookup",
                "roles": (StaffRole.ADMIN, StaffRole.WAREHOUSE, StaffRole.FINANCE),
                "description": "查询批次并追踪其入库、货架、销售和回滚全过程。",
                "role_hints": {
                    StaffRole.ADMIN: "按批次排查争议单据或异常库存流转。",
                    StaffRole.WAREHOUSE: "追踪批次从到货到货架及后续结果的全链路。",
                    StaffRole.FINANCE: "在对账异常或报表差异时回查批次历史。",
                },
                "related_endpoints": {"reports.traceability_lookup", "reports.traceability"},
            },
            {
                "label": "库存报表",
                "icon": "reports",
                "endpoint": "reports.inventory_report",
                "roles": (StaffRole.ADMIN, StaffRole.WAREHOUSE, StaffRole.FINANCE),
                "description": "按批次、供应商和可售状态查看库存余额。",
                "role_hints": {
                    StaffRole.ADMIN: "从运营和报表两个视角查看当前库存状态。",
                    StaffRole.WAREHOUSE: "在实物处理前核对仓库与货架库存总量。",
                    StaffRole.FINANCE: "结合采购和销售结果核对库存余额。",
                },
                "related_endpoints": {"reports.inventory_report"},
            },
        ),
    },
    {
        "title": "财务分析",
        "items": (
            {
                "label": "促销策略",
                "icon": "promotions",
                "endpoint": "promotions.list_promotions",
                "roles": (StaffRole.ADMIN, StaffRole.FINANCE),
                "description": "维护促销规则、适用范围和生效时间窗口。",
                "role_hints": {
                    StaffRole.ADMIN: "核查促销配置是否与门店运行一致。",
                    StaffRole.FINANCE: "创建并维护结账时使用的促销策略。",
                },
                "related_endpoints": {
                    "promotions.list_promotions",
                    "promotions.create_promotion",
                    "promotions.update_promotion",
                    "promotions.active_promotions",
                },
            },
            {
                "label": "销售报表",
                "icon": "chart",
                "endpoint": "reports.sales_report",
                "roles": (StaffRole.ADMIN, StaffRole.FINANCE),
                "description": "分析作废调整后的销售总额、实收和有效销售口径。",
                "role_hints": {
                    StaffRole.ADMIN: "确认关键运营动作是否已反映到报表视图。",
                    StaffRole.FINANCE: "复核销售表现和有效订单统计口径。",
                },
                "related_endpoints": {"reports.sales_report", "reports.export_report"},
            },
            {
                "label": "系统日志",
                "icon": "logs",
                "endpoint": "system.system_logs",
                "roles": (StaffRole.ADMIN, StaffRole.FINANCE),
                "description": "筛选、查看并导出结构化操作日志。",
                "role_hints": {
                    StaffRole.ADMIN: "审计关键操作，并按筛选条件导出日志。",
                    StaffRole.FINANCE: "查看与审批、报表和对账相关的操作日志。",
                },
                "related_endpoints": {
                    "system.system_logs",
                    "system.export_logs",
                },
            },
            {
                "label": "数据库维护",
                "icon": "database",
                "endpoint": "system.database_maintenance",
                "roles": (StaffRole.ADMIN,),
                "description": "执行 SQL Server .bak 备份与受控恢复。",
                "role_hints": {
                    StaffRole.ADMIN: "生成安全备份，观察维护模式，并执行恢复演练。",
                },
                "related_endpoints": {
                    "system.database_maintenance",
                    "system.create_backup",
                    "system.restore_backup",
                },
            },
        ),
    },
)


def resolve_role(current_staff) -> StaffRole | None:
    if current_staff is None:
        return None
    role = getattr(current_staff, "role", None)
    if isinstance(role, StaffRole):
        return role
    return StaffRole(int(current_staff.staff_auth))


def build_navigation(role: StaffRole, *, active_endpoint: str | None) -> list[dict[str, object]]:
    sections: list[dict[str, object]] = []
    for section in NAVIGATION_SPEC:
        items: list[dict[str, object]] = []
        for item in section["items"]:
            if role not in item["roles"]:
                continue
            related_endpoints = set(item.get("related_endpoints", ()))
            related_endpoints.add(item["endpoint"])
            items.append(
                {
                    "label": item["label"],
                    "href": url_for(item["endpoint"]),
                    "description": item["description"],
                    "role_hint": item["role_hints"].get(role, item["description"]),
                    "icon_key": item.get("icon", "default"),
                    "active": active_endpoint in related_endpoints,
                }
            )
        if items:
            sections.append(
                {
                    "title": section["title"],
                    "items": items,
                    "active": any(item["active"] for item in items),
                }
            )
    return sections


def build_dashboard_sections(role: StaffRole) -> list[dict[str, object]]:
    sections: list[dict[str, object]] = []
    for section in NAVIGATION_SPEC:
        if section["title"] == "概览":
            continue
        items: list[dict[str, object]] = []
        for item in section["items"]:
            if role not in item["roles"]:
                continue
            items.append(
                {
                    "label": item["label"],
                    "href": url_for(item["endpoint"]),
                    "description": item["description"],
                    "role_hint": item["role_hints"].get(role, item["description"]),
                    "icon_key": item.get("icon", "default"),
                }
            )
        if items:
            sections.append({"title": section["title"], "items": items})
    return sections


def get_workspace(role: StaffRole) -> dict[str, object]:
    return ROLE_WORKSPACE[role]


def get_dashboard_metrics(
    role: StaffRole, session: Session
) -> list[dict[str, object]]:
    """Return four role-specific metric cards using read-only aggregate queries."""
    today = date.today()
    today_start = datetime.combine(today, time.min)
    month_start = datetime.combine(today.replace(day=1), time.min)
    metrics: list[dict[str, object]]

    if role == StaffRole.WAREHOUSE:
        pending = session.scalar(
            select(func.count()).select_from(ProductBatch).where(
                ProductBatch.batch_status == 1,
                ProductBatch.warehouse_stock > 0,
                ProductBatch.shelf_location.is_(None),
            )
        )
        low_stock = session.scalar(
            select(func.count()).select_from(ProductBatch).where(
                ProductBatch.batch_status == 1,
                ProductBatch.shelf_location.isnot(None),
                ProductBatch.shelf_stock > 0,
                ProductBatch.shelf_stock < 2,
            )
        )
        total = session.scalar(
            select(func.count()).select_from(ProductBatch).where(
                ProductBatch.batch_status == 1,
            )
        )
        on_shelf = session.scalar(
            select(func.count()).select_from(ProductBatch).where(
                ProductBatch.batch_status == 1,
                ProductBatch.shelf_location.isnot(None),
                ProductBatch.shelf_stock > 0,
            )
        )
        shelf_pct = round((on_shelf or 0) / (total or 1) * 100)
        metrics = [
            {"label": "待上架批次", "value": pending or 0, "unit": "批", "hint": "仓库有货但未分配货位"},
            {"label": "货架低库存", "value": low_stock or 0, "unit": "批", "hint": "货架库存不足 2 件"},
            {"label": "活跃批次数", "value": total or 0, "unit": "批", "hint": "当前在册批次总数"},
            {"label": "货架覆盖率", "value": shelf_pct, "unit": "%", "hint": "已上架且有货的批次占比"},
        ]

    elif role == StaffRole.CASHIER:
        today_orders = session.scalar(
            select(func.count()).select_from(Order).where(
                Order.transaction_time >= today_start,
            )
        )
        today_amount = session.scalar(
            select(func.sum(Order.actual_amount)).select_from(Order).where(
                Order.transaction_time >= today_start,
                Order.order_status != int(OrderStatus.VOIDED),
            )
        )
        member_count = session.scalar(
            select(func.count()).select_from(Member)
        )
        pending_voids = session.scalar(
            select(func.count()).select_from(Order).where(
                Order.order_status == int(OrderStatus.PENDING_VOID),
            )
        )
        metrics = [
            {"label": "今日交易笔数", "value": today_orders or 0, "unit": "笔", "hint": "今日全部订单"},
            {"label": "今日有效交易额", "value": f"{today_amount or 0:.2f}", "unit": "元", "hint": "不含已作废订单"},
            {"label": "会员总数", "value": member_count or 0, "unit": "人", "hint": "在册会员"},
            {"label": "待处理作废", "value": pending_voids or 0, "unit": "单", "hint": "等待审批的作废申请"},
        ]

    elif role == StaffRole.ADMIN:
        active_staff = session.scalar(
            select(func.count()).select_from(Staff).where(
                Staff.employment_status == int(EmploymentStatus.ACTIVE),
            )
        )
        total = session.scalar(
            select(func.count()).select_from(ProductBatch).where(
                ProductBatch.batch_status == 1,
            )
        )
        pending_voids = session.scalar(
            select(func.count()).select_from(Order).where(
                Order.order_status == int(OrderStatus.PENDING_VOID),
            )
        )
        sellable = session.scalar(
            select(func.count()).select_from(ProductBatch).where(
                ProductBatch.batch_status == 1,
                ProductBatch.shelf_stock > 0,
                ProductBatch.expiry_date >= today,
            )
        )
        metrics = [
            {"label": "在职员工数", "value": active_staff or 0, "unit": "人", "hint": "当前在职员工"},
            {"label": "活跃批次数", "value": total or 0, "unit": "批", "hint": "在册批次总数"},
            {"label": "待审批作废", "value": pending_voids or 0, "unit": "单", "hint": "等待管理员审批"},
            {"label": "可售批次数", "value": sellable or 0, "unit": "批", "hint": "未过期且有货架库存"},
        ]

    elif role == StaffRole.FINANCE:
        month_amount = session.scalar(
            select(func.sum(Order.actual_amount)).select_from(Order).where(
                Order.transaction_time >= month_start,
                Order.order_status != int(OrderStatus.VOIDED),
            )
        )
        active_promotions = session.scalar(
            select(func.count()).select_from(PromotionStrategy).where(
                PromotionStrategy.status == int(RecordStatus.ACTIVE),
            )
        )
        total = session.scalar(
            select(func.count()).select_from(ProductBatch).where(
                ProductBatch.batch_status == 1,
            )
        )
        member_count = session.scalar(
            select(func.count()).select_from(Member)
        )
        metrics = [
            {"label": "本月净销售额", "value": f"{month_amount or 0:.2f}", "unit": "元", "hint": "不含已作废订单"},
            {"label": "有效促销数", "value": active_promotions or 0, "unit": "个", "hint": "当前生效的促销策略"},
            {"label": "活跃批次数", "value": total or 0, "unit": "批", "hint": "在册批次总数"},
            {"label": "会员总数", "value": member_count or 0, "unit": "人", "hint": "在册会员"},
        ]

    else:
        metrics = []

    return metrics
