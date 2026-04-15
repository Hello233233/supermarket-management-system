"""Role-aware navigation and dashboard metadata."""

# ruff: noqa: E501

from __future__ import annotations

from flask import url_for

from app.models.enums import StaffRole

ALL_ROLES = tuple(StaffRole)

ROLE_WORKSPACE = {
    StaffRole.ADMIN: {
        "title": "Administrator Workspace",
        "summary": "Manage master data, supervise cross-role operations, and review store-wide exceptions.",
        "capabilities": [
            "Maintain staff accounts, supplier records, and product availability.",
            "Operate inventory flows, approve whole-order voids, and inspect system-level activity.",
            "Access every role-facing page when coordinating end-to-end verification.",
        ],
    },
    StaffRole.CASHIER: {
        "title": "Cashier Workspace",
        "summary": "Complete checkout quickly, maintain member data at the counter, and submit abnormal orders for review.",
        "capabilities": [
            "Use the POS page for batch-based checkout and receipt confirmation.",
            "Search, create, and update member profiles during checkout.",
            "Review sales history and submit whole-order void requests when needed.",
        ],
    },
    StaffRole.WAREHOUSE: {
        "title": "Warehouse Workspace",
        "summary": "Keep batch stock accurate from inbound through shelf movement, alerts, and lifecycle tracing.",
        "capabilities": [
            "Manage inbound, putaway, transfer, shelf removal, and scrap operations.",
            "Maintain products and verify supplier status before stock movements.",
            "Track alerts, inventory balances, and batch traceability details.",
        ],
    },
    StaffRole.FINANCE: {
        "title": "Finance Workspace",
        "summary": "Monitor promotions, inspect sales and inventory reports, and audit operational logs.",
        "capabilities": [
            "Maintain promotion strategies and review currently effective pricing rules.",
            "Analyze sales and inventory reports, then export financial evidence.",
            "Inspect supplier data, traceability records, and system logs for reconciliation.",
        ],
    },
}

NAVIGATION_SPEC = (
    {
        "title": "Overview",
        "items": (
            {
                "label": "Dashboard",
                "endpoint": "dashboard",
                "roles": ALL_ROLES,
                "description": "Start from a role-aware overview with shortcuts to your daily pages.",
                "role_hints": {
                    StaffRole.ADMIN: "Review every module from a single control point.",
                    StaffRole.CASHIER: "Jump straight to checkout, members, and order review.",
                    StaffRole.WAREHOUSE: "Open inbound, shelf operations, alerts, and stock tracing.",
                    StaffRole.FINANCE: "Reach promotions, reports, and logs without hunting for routes.",
                },
                "related_endpoints": {"dashboard", "index"},
            },
        ),
    },
    {
        "title": "Administration",
        "items": (
            {
                "label": "Staff",
                "endpoint": "staff.list_staff",
                "roles": (StaffRole.ADMIN,),
                "description": "Manage employee accounts, roles, and employment status.",
                "role_hints": {
                    StaffRole.ADMIN: "Create staff accounts, adjust permissions, and deactivate employees.",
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
                "label": "Suppliers",
                "endpoint": "suppliers.list_suppliers",
                "roles": (StaffRole.ADMIN, StaffRole.WAREHOUSE, StaffRole.FINANCE),
                "description": "Review supplier records and business status used by purchasing and analysis.",
                "role_hints": {
                    StaffRole.ADMIN: "Create, edit, and disable supplier records.",
                    StaffRole.WAREHOUSE: "Check supplier availability before inbound operations.",
                    StaffRole.FINANCE: "Audit supplier information referenced by reports and promotions.",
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
        "title": "Storefront",
        "items": (
            {
                "label": "Point of Sale",
                "endpoint": "pos.pos_page",
                "roles": (StaffRole.ADMIN, StaffRole.CASHIER),
                "description": "Run batch-based checkout, member binding, and receipt confirmation.",
                "role_hints": {
                    StaffRole.ADMIN: "Validate checkout flows end-to-end or assist counter staff.",
                    StaffRole.CASHIER: "Add sellable batches, bind members, and complete checkout.",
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
                "label": "Members",
                "endpoint": "members.list_members",
                "roles": (StaffRole.ADMIN, StaffRole.CASHIER),
                "description": "Maintain member profiles used by checkout and loyalty points.",
                "role_hints": {
                    StaffRole.ADMIN: "Manage member data and validate deletion guards.",
                    StaffRole.CASHIER: "Search, create, and edit member profiles at the counter.",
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
                "label": "Sales Orders",
                "endpoint": "sales.list_sales",
                "roles": (StaffRole.ADMIN, StaffRole.CASHIER, StaffRole.FINANCE),
                "description": "Browse order history, inspect details, and handle role-specific void actions.",
                "role_hints": {
                    StaffRole.ADMIN: "Review and approve or reject whole-order void requests.",
                    StaffRole.CASHIER: "Inspect order details and submit void requests when required.",
                    StaffRole.FINANCE: "Query order history for reconciliation without changing order state.",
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
        "title": "Inventory",
        "items": (
            {
                "label": "Products & Batches",
                "endpoint": "products.list_products",
                "roles": (StaffRole.ADMIN, StaffRole.WAREHOUSE),
                "description": "Maintain sellable products, batch metadata, and QR-ready batch records.",
                "role_hints": {
                    StaffRole.ADMIN: "Control product availability and batch metadata across the store.",
                    StaffRole.WAREHOUSE: "Maintain batch details used by inbound, shelf, and alert flows.",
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
                "label": "Inbound",
                "endpoint": "inventory.inbound_page",
                "roles": (StaffRole.ADMIN, StaffRole.WAREHOUSE),
                "description": "Record stock receipt and revert inbound entries while warehouse stock remains intact.",
                "role_hints": {
                    StaffRole.ADMIN: "Audit and correct inbound operations directly.",
                    StaffRole.WAREHOUSE: "Receive stock, verify batch IDs, and revert mistaken inbound records.",
                },
                "related_endpoints": {
                    "inventory.inbound_page",
                    "inventory.create_inbound",
                    "inventory.revert_inbound",
                    "inventory.scrap_inventory",
                },
            },
            {
                "label": "Shelf Management",
                "endpoint": "inventory.shelf_page",
                "roles": (StaffRole.ADMIN, StaffRole.WAREHOUSE),
                "description": "Move stock between warehouse and shelf locations with explicit batch tracking.",
                "role_hints": {
                    StaffRole.ADMIN: "Inspect or intervene in shelf allocation issues.",
                    StaffRole.WAREHOUSE: "Put away stock, transfer shelf locations, and remove batches from shelves.",
                },
                "related_endpoints": {
                    "inventory.shelf_page",
                    "inventory.putaway",
                    "inventory.transfer",
                    "inventory.remove_from_shelf",
                },
            },
            {
                "label": "Alerts",
                "endpoint": "reports.alerts",
                "roles": (StaffRole.ADMIN, StaffRole.WAREHOUSE),
                "description": "Watch low-stock, near-expiry, and unsellable batch conditions.",
                "role_hints": {
                    StaffRole.ADMIN: "Monitor inventory risk across the store.",
                    StaffRole.WAREHOUSE: "Prioritize urgent batch handling from live inventory alerts.",
                },
                "related_endpoints": {"reports.alerts"},
            },
            {
                "label": "Traceability",
                "endpoint": "reports.traceability_lookup",
                "roles": (StaffRole.ADMIN, StaffRole.WAREHOUSE, StaffRole.FINANCE),
                "description": "Look up a batch and follow its lifecycle across inbound, shelf, sales, and rollback events.",
                "role_hints": {
                    StaffRole.ADMIN: "Investigate disputes or unusual stock movements at batch level.",
                    StaffRole.WAREHOUSE: "Trace a batch from receipt to shelf operations and downstream outcomes.",
                    StaffRole.FINANCE: "Trace batch history when reconciling exceptions or report variances.",
                },
                "related_endpoints": {"reports.traceability_lookup", "reports.traceability"},
            },
            {
                "label": "Inventory Report",
                "endpoint": "reports.inventory_report",
                "roles": (StaffRole.ADMIN, StaffRole.WAREHOUSE, StaffRole.FINANCE),
                "description": "Inspect stock balances by batch, supplier, and sellable state.",
                "role_hints": {
                    StaffRole.ADMIN: "Review current stock posture across operational and reporting lenses.",
                    StaffRole.WAREHOUSE: "Check warehouse and shelf totals before physical handling.",
                    StaffRole.FINANCE: "Compare stock balances with purchasing and sales outcomes.",
                },
                "related_endpoints": {"reports.inventory_report"},
            },
        ),
    },
    {
        "title": "Finance",
        "items": (
            {
                "label": "Promotions",
                "endpoint": "promotions.list_promotions",
                "roles": (StaffRole.ADMIN, StaffRole.FINANCE),
                "description": "Maintain promotion rules, scopes, and validity windows.",
                "role_hints": {
                    StaffRole.ADMIN: "Review promotion setup and cross-check store behavior.",
                    StaffRole.FINANCE: "Create and maintain promotion strategies used during checkout.",
                },
                "related_endpoints": {
                    "promotions.list_promotions",
                    "promotions.create_promotion",
                    "promotions.update_promotion",
                    "promotions.active_promotions",
                },
            },
            {
                "label": "Sales Report",
                "endpoint": "reports.sales_report",
                "roles": (StaffRole.ADMIN, StaffRole.FINANCE),
                "description": "Analyze gross, net, and counted sales after void-state adjustments.",
                "role_hints": {
                    StaffRole.ADMIN: "Validate whether operational events are reflected in the reporting view.",
                    StaffRole.FINANCE: "Review sales performance and confirm counted-versus-voided order totals.",
                },
                "related_endpoints": {"reports.sales_report", "reports.export_report"},
            },
            {
                "label": "System Logs",
                "endpoint": "system.system_logs",
                "roles": (StaffRole.ADMIN, StaffRole.FINANCE),
                "description": "Audit structured activity logs and inspect backup or restore registrations.",
                "role_hints": {
                    StaffRole.ADMIN: "Audit critical operations and execute backup or restore endpoints.",
                    StaffRole.FINANCE: "Review logs related to approval, reporting, and operational reconciliation.",
                },
                "related_endpoints": {
                    "system.system_logs",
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
        if section["title"] == "Overview":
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
                }
            )
        if items:
            sections.append({"title": section["title"], "items": items})
    return sections


def get_workspace(role: StaffRole) -> dict[str, object]:
    return ROLE_WORKSPACE[role]
