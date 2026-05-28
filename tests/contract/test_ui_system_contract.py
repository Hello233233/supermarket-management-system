from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _read(relative_path: str) -> str:
    return (ROOT / relative_path).read_text(encoding="utf-8")


def test_base_template_loads_shared_ui_css_and_preserves_help_contract() -> None:
    base_html = _read("app/templates/base.html")

    assert "css/ui.css" in base_html
    assert 'data-help-module="{{ current_help_module }}"' in base_html
    assert "url_for('help.module_help', module_name='__MODULE__')" in base_html
    assert "/api/help/" not in base_html


def test_shared_ui_primitives_are_available_to_templates() -> None:
    ui_css = _read("app/static/css/ui.css")
    ui_macros = _read("app/templates/shared/ui.html")
    icon_macros = _read("app/templates/shared/icons.html")

    for css_class in (
        ".ui-page-header",
        ".ui-filter-card",
        ".ui-data-card",
        ".ui-table",
        ".ui-actions",
        ".ui-pagination",
        ".ui-empty-state",
        ".ui-summary-grid",
        ".ui-status-badge",
        ".ui-icon",
        ".system-readonly-field",
        ".status-switch-card",
    ):
        assert css_class in ui_css

    for macro_name in (
        "page_header",
        "pagination",
        "empty_state",
        "status_badge",
        "filter_actions",
    ):
        assert f"macro {macro_name}(" in ui_macros

    assert "macro icon(" in icon_macros
    assert "Bootstrap Icons" in icon_macros


def test_pagination_controls_keep_intrinsic_button_widths() -> None:
    ui_css = _read("app/static/css/ui.css")
    ui_macros = _read("app/templates/shared/ui.html")

    assert "ui-pagination__previous" in ui_macros
    assert ".ui-pagination__previous" in ui_css
    assert "justify-self: start;" in ui_css
    assert ".ui-pagination .btn {\n    width: 100%;" not in ui_css


def test_sales_report_chart_grid_does_not_stretch_collapsed_cards() -> None:
    sales_report_css = _read("app/static/css/sales-report.css")

    assert ".charts-row" in sales_report_css
    assert "align-items: start;" in sales_report_css


def test_phase_28_page_headers_use_supported_icons_and_descriptive_subtitles() -> None:
    expectations = {
        "app/templates/inventory/inbound.html": 'icon_name="inbound"',
        "app/templates/inventory/scrap.html": 'icon_name="scrap"',
        "app/templates/inventory/shelf.html": 'icon_name="shelf"',
        "app/templates/system/logs.html": 'icon_name="logs"',
    }

    for template_path, expected_icon in expectations.items():
        assert expected_icon in _read(template_path)

    sales_list_html = _read("app/templates/sales/list.html")
    reports_sales_html = _read("app/templates/reports/sales.html")
    system_logs_html = _read("app/templates/system/logs.html")

    assert "按时间、收银员、会员姓名和审批状态查询订单。" in sales_list_html
    assert "按日期、状态、员工、商品和供应商分析销售订单。" in reports_sales_html
    assert "筛选、查看并导出结构化操作日志。" in system_logs_html
    assert '"订单数：" ~ summary.orderCount' not in reports_sales_html
    assert '"当前共 " ~ total' not in system_logs_html


def test_major_route_entrypoints_remain_registered(app) -> None:
    routes = {rule.rule for rule in app.url_map.iter_rules()}

    for expected_route in (
        "/products/new",
        "/members/new",
        "/suppliers/new",
        "/staff/new",
        "/promotions/new",
        "/alerts/export",
        "/reports/export",
        "/system/database-maintenance",
    ):
        assert expected_route in routes


def test_dashboard_uses_semantic_icons_instead_of_label_initials() -> None:
    dashboard_html = _read("app/templates/dashboard.html")
    navigation_py = _read("app/utils/navigation.py")

    assert 'item["label"][0]' not in dashboard_html
    assert "dashboard-shortcut-icon" in dashboard_html
    assert "icon_key" in navigation_py


def test_master_data_pages_use_common_layout_surfaces() -> None:
    expectations = {
        "app/templates/products/list.html": (
            ("ui-page-header", "ui.page_header"),
            "ui-filter-card",
            "ui-data-card",
            "ui-table",
            "ui-actions",
            ("ui-pagination", "ui.pagination"),
            ("ui-empty-state", "ui.empty_state"),
        ),
        "app/templates/members/list.html": (
            ("ui-page-header", "ui.page_header"),
            "ui-filter-card",
            "ui-data-card",
            "ui-table",
            "ui-actions",
            ("ui-pagination", "ui.pagination"),
            ("ui-empty-state", "ui.empty_state"),
            ("search-input", "ui.search_input"),
        ),
        "app/templates/suppliers/list.html": (
            ("ui-page-header", "ui.page_header"),
            "ui-filter-card",
            "ui-data-card",
            "ui-table",
            "ui-actions",
            ("ui-pagination", "ui.pagination"),
            ("ui-status-badge", "ui.status_badge"),
        ),
        "app/templates/staff/list.html": (
            ("ui-page-header", "ui.page_header"),
            "ui-filter-card",
            "ui-data-card",
            "ui-table",
            "ui-actions",
            ("ui-pagination", "ui.pagination"),
            ("ui-status-badge", "ui.status_badge"),
        ),
    }

    for template_path, required_tokens in expectations.items():
        template = _read(template_path)
        for token_or_candidates in required_tokens:
            candidates = (
                token_or_candidates
                if isinstance(token_or_candidates, tuple)
                else (token_or_candidates,)
            )
            assert any(token in template for token in candidates), (
                f"{template_path} missing one of {candidates}"
            )


def test_supplier_search_field_uses_shared_search_macro() -> None:
    suppliers_html = _read("app/templates/suppliers/list.html")
    ui_css = _read("app/static/css/ui.css")

    assert "ui.search_input(" in suppliers_html
    assert 'name="q"' in suppliers_html
    assert 'size="lg"' in suppliers_html
    assert ".search-input--lg .form-control" in ui_css
    assert ".search-input__icon" in ui_css
    assert "pointer-events: none;" in ui_css


def test_supplier_filters_use_two_row_layout_with_full_width_search() -> None:
    suppliers_html = _read("app/templates/suppliers/list.html")

    assert 'class="ui-filter-toolbar mb-2"' in suppliers_html
    assert "ui.search_input(" in suppliers_html
    assert 'class="ui-actions"' in suppliers_html
    assert 'name="status" value="all"' in suppliers_html
    assert 'name="status" value="enabled"' in suppliers_html
    assert 'name="status" value="disabled"' in suppliers_html


def test_member_search_button_matches_large_search_field_height() -> None:
    members_html = _read("app/templates/members/list.html")
    ui_css = _read("app/static/css/ui.css")

    assert "ui.search_input(" in members_html
    assert 'size="lg"' in members_html
    assert 'class="btn btn-primary btn-lg" type="submit">搜索</button>' in members_html
    assert 'data-search-wrapper' not in members_html  # rendered by macro, not inline
    assert ".search-input__clear" in ui_css


def test_product_filters_use_two_row_layout_with_large_search_button_and_icon() -> None:
    products_html = _read("app/templates/products/list.html")
    ui_css = _read("app/static/css/ui.css")

    assert 'class="ui-filter-toolbar mb-2"' in products_html
    assert "ui.search_input(" in products_html
    assert 'size="lg"' in products_html
    assert 'class="btn btn-primary btn-lg" type="submit">搜索</button>' in products_html
    assert (
        'class="d-flex flex-wrap align-items-center justify-content-between gap-2"'
        in products_html
    )
    assert 'form-check form-check-inline mb-0 ms-auto' in products_html
    assert (
        "document.getElementById('product_page_input').value='1';this.form.submit()"
        in products_html
    )
    assert ".search-input input[type=\"search\"]::-webkit-search-cancel-button" in ui_css
    assert "display: none;" in ui_css


def test_promotion_filters_place_permanent_toggle_on_bottom_right_action_row() -> None:
    promotions_html = _read("app/templates/promotions/list.html")

    assert 'class="col-md-12"' not in promotions_html
    assert (
        'class="col-12 d-flex flex-wrap justify-content-between align-items-center gap-2"'
        in promotions_html
    )
    assert 'class="form-check mb-0 ms-auto"' in promotions_html
    assert 'data-permanent-filter' in promotions_html


def test_promotion_status_filter_uses_its_own_full_width_row() -> None:
    promotions_html = _read("app/templates/promotions/list.html")

    assert 'class="col-md-3">' in promotions_html
    assert 'class="col-12">' in promotions_html
    assert '<label class="form-label">状态</label>' in promotions_html
    assert 'name="status" value="expired"' in promotions_html
    assert 'name="status" value="not_started"' in promotions_html


def test_promotion_keyword_field_expands_and_uses_search_macro() -> None:
    promotions_html = _read("app/templates/promotions/list.html")
    ui_css = _read("app/static/css/ui.css")

    assert 'class="col-md-6"' in promotions_html
    assert "ui.search_input(" in promotions_html
    assert 'size="sm"' in promotions_html
    assert (
        ".search-input--sm .search-input__icon .ui-icon" in ui_css
        or ".search-input--sm" in ui_css
    )
    assert ".search-input__clear" in ui_css
    assert ".search-input--sm.search-input--has-value .form-control" in ui_css
    # No inline data attributes from old pattern
    assert 'data-search-clear-target' not in promotions_html
    assert 'data-search-clear-button' not in promotions_html
    assert 'data-search-clear-wrapper' not in promotions_html


def test_alert_export_help_button_matches_neighboring_export_button_size_contract() -> None:
    alerts_html = _read("app/templates/reports/alerts.html")

    assert 'class="btn btn-outline-primary" href="{{ export_url }}">导出 Excel</a>' in alerts_html
    assert 'class="btn btn-outline-secondary alert-export-help"' in alerts_html
    assert "btn btn-sm btn-outline-secondary alert-export-help" not in alerts_html
    assert "border-radius: 999px;" in alerts_html
    assert "width: 14px;" in alerts_html
    assert "height: 14px;" in alerts_html
    assert "font-size: 0.625rem;" in alerts_html


def test_sales_filters_use_search_macro_for_staff_and_name_inputs() -> None:
    sales_html = _read("app/templates/sales/list.html")

    assert sales_html.count("ui.search_input(") >= 2
    assert 'id="staff_id"' in sales_html
    assert 'id="name"' in sales_html
    assert 'size="sm"' in sales_html


def test_inventory_report_batch_filter_uses_search_macro() -> None:
    inventory_html = _read("app/templates/reports/inventory.html")

    assert "ui.search_input(" in inventory_html
    assert 'name="batch_id"' in inventory_html
    assert 'size="sm"' in inventory_html
    # No inline data attributes from old pattern
    assert 'data-search-clear-target' not in inventory_html
    assert 'data-search-clear-button' not in inventory_html
    assert 'data-search-clear-wrapper' not in inventory_html


def test_representative_future_pages_expose_ui_contract_targets() -> None:
    shelf_html = _read("app/templates/inventory/shelf.html")
    reports_sales_html = _read("app/templates/reports/sales.html")
    reports_inventory_html = _read("app/templates/reports/inventory.html")
    system_logs_html = _read("app/templates/system/logs.html")

    assert "符合条件批次数" in shelf_html
    assert "ui-actions" in shelf_html

    for template in (reports_sales_html, reports_inventory_html, system_logs_html):
        assert "ui-filter-card" in template
        assert "ui-data-card" in template
        assert "ui-actions" in template


def test_inventory_pages_expose_phase_28_ui_and_feedback_contracts() -> None:
    expectations = {
        "app/templates/inventory/inbound.html": (
            ("ui-page-header", "ui.page_header"),
            "ui-filter-card",
            "ui-data-card",
            "data-inbound-feedback",
            "fetch(form.action",
            "入库成功",
        ),
        "app/templates/inventory/scrap.html": (
            ("ui-page-header", "ui.page_header"),
            "ui-filter-card",
            "ui-data-card",
            "data-scrap-feedback",
            "fetch(form.action",
            "报废成功",
        ),
        "app/templates/inventory/shelf.html": (
            ("ui-page-header", "ui.page_header"),
            "符合条件批次数",
            "ui-filter-card",
            "ui-data-card",
            "ui-table",
            "ui-actions",
            ("ui-pagination", "ui.pagination"),
        ),
        "app/templates/inventory/shelf_edit.html": (
            ("ui-page-header", "ui.page_header"),
            "ui-summary-grid",
            "ui-data-card",
            "data-shelf-summary",
            "data-shelf-feedback",
            "data-shelf-action-form",
            "data-shelf-action-submit",
            "novalidate",
        ),
    }

    for template_path, required_tokens in expectations.items():
        template = _read(template_path)
        for token_or_candidates in required_tokens:
            candidates = (
                token_or_candidates
                if isinstance(token_or_candidates, tuple)
                else (token_or_candidates,)
            )
            assert any(token in template for token in candidates), (
                f"{template_path} missing one of {candidates}"
            )


def test_core_page_groups_expose_phase_28_ui_contracts() -> None:
    expectations = {
        "app/templates/sales/list.html": (
            ("ui-page-header", "ui.page_header"),
            "ui-filter-card",
            "ui-data-card",
            "ui-table",
            "ui-actions",
            ("ui-pagination", "ui.pagination"),
        ),
        "app/templates/sales/detail.html": (
            ("ui-page-header", "ui.page_header"),
            "ui-summary-grid",
            "ui-data-card",
            "ui-table",
            "ui-empty-state",
            "action=\"{{ url_for('sales.request_void'",
            "action=\"{{ url_for('sales.approve_void'",
            "action=\"{{ url_for('sales.reject_void'",
        ),
        "app/templates/reports/sales.html": (
            ("ui-page-header", "ui.page_header"),
            "ui-filter-card",
            "ui-data-card",
            "ui-summary-grid",
            "ui-table",
            "ui-actions",
            ("ui-pagination", "ui.pagination"),
            "{{ export_url }}",
        ),
        "app/templates/reports/inventory.html": (
            ("ui-page-header", "ui.page_header"),
            "ui-filter-card",
            "ui-data-card",
            "ui-summary-grid",
            "ui-table",
            "ui-actions",
            ("ui-pagination", "ui.pagination"),
            "current_role in (StaffRole.ADMIN, StaffRole.FINANCE)",
        ),
        "app/templates/system/logs.html": (
            ("ui-page-header", "ui.page_header"),
            "ui-filter-card",
            "ui-data-card",
            "ui-table",
            "ui-actions",
            ("ui-pagination", "ui.pagination"),
            "{{ export_url }}",
            "/system/backup",
        ),
        "app/templates/reports/alerts.html": (
            ("ui-page-header", "ui.page_header"),
            "ui-data-card",
            "ui-table",
            "ui-actions",
            ("ui-pagination", "ui.pagination"),
            "页面为紧凑摘要",
            "data-alert-recommendation",
        ),
        "app/templates/reports/traceability_lookup.html": (
            ("ui-page-header", "ui.page_header"),
            "ui-data-card",
            "form-control-lg",
        ),
        "app/templates/reports/traceability.html": (
            ("ui-page-header", "ui.page_header"),
            "ui-summary-grid",
            "批次状态",
            "ui-data-card",
            "ui-table",
            "ui.empty_state",
        ),
        "app/templates/promotions/list.html": (
            ("ui-page-header", "ui.page_header"),
            "ui-filter-card",
            "ui-data-card",
            "ui-table",
            "ui-actions",
            "business_status_badge(strategy)",
        ),
        "app/templates/promotions/detail.html": (
            ("ui-page-header", "ui.page_header"),
            "ui-summary-grid",
            "ui-data-card",
            "business_status_badge",
            "url_for('promotions.edit_promotion'",
        ),
        "app/templates/pos/index.html": (
            "pos-workbench",
            "ui-data-card",
            "ui-table",
            "ui-empty-state",
            "data-preview-promotions",
            "data-action=\"clear-cart\"",
        ),
        "app/templates/pos/checkout_result.html": (
            ("ui-page-header", "ui.page_header"),
            "ui-summary-grid",
            "ui-data-card",
            "ui-table",
            "ui-empty-state",
            "url_for('pos.pos_page')",
        ),
        "app/templates/system/database_maintenance.html": (
            ("ui-page-header", "ui.page_header"),
            "ui-data-card",
            "data-maintenance-mode",
            "data-backup-result",
            "data-restore-result",
            "btn-danger",
        ),
    }

    for template_path, required_tokens in expectations.items():
        template = _read(template_path)
        for token_or_candidates in required_tokens:
            candidates = (
                token_or_candidates
                if isinstance(token_or_candidates, tuple)
                else (token_or_candidates,)
            )
            is_system_backup_token = (
                template_path == "app/templates/system/logs.html"
                and candidates == ("/system/backup",)
            )
            if is_system_backup_token:
                assert candidates[0] not in template, (
                    "system logs page must not expose database maintenance forms"
                )
                continue
            assert any(token in template for token in candidates), (
                f"{template_path} missing one of {candidates}"
            )


# ── Phase 29: Search Input UI Consolidation ──────────────────────────────

def test_shared_search_macro_exists_with_lg_and_sm_variants() -> None:
    ui_macros = _read("app/templates/shared/ui.html")
    icons_macros = _read("app/templates/shared/icons.html")

    assert 'macro search_input(' in ui_macros

    # The macro renders size-variant classes via template expression
    assert "search-input--" in ui_macros
    assert "{{ size }}" in ui_macros

    # Search icon reuses shared icons
    assert 'icons.icon("search")' in ui_macros or "icons.icon('search')" in ui_macros

    # Clear button is a real button
    assert 'type="button"' in ui_macros
    assert "aria-label" in ui_macros

    # Verify the search icon exists in icons.html
    assert 'name in ("traceability", "search")' in icons_macros


def test_shared_search_css_classes_are_present_in_ui_css() -> None:
    ui_css = _read("app/static/css/ui.css")

    css_classes = (
        ".search-input",
        ".search-input--lg",
        ".search-input--sm",
        ".search-input__icon",
        ".search-input__clear",
        ".search-input--has-value",
    )
    for css_class in css_classes:
        assert css_class in ui_css, f"Missing CSS class: {css_class}"

    # Clear button hover cursor
    assert ".search-input__clear" in ui_css
    assert "cursor: pointer;" in ui_css

    # No dependency on webkit cancel button as primary clear mechanism
    # (The shared CSS may still style it for fallback, but the primary clear
    # mechanism must be the real button, not a pseudo-element.)


def test_shared_search_js_file_is_registered_in_base_template() -> None:
    base_html = _read("app/templates/base.html")

    assert "ui-search.js" in base_html
    assert 'src="{{' in base_html or "src='" in base_html


def test_search_input_js_supports_multiple_inputs_per_page() -> None:
    """The shared JS must use querySelectorAll and per-wrapper event binding,
    not querySelector which only targets the first match."""
    js = _read("app/static/js/ui-search.js")

    assert "querySelectorAll" in js

    # Must not use document.querySelector for the wrapper/input/button
    # because that breaks with multiple search inputs on the same page.
    assert 'document.querySelector("[data-search-clear-wrapper]")' not in js
    assert 'document.querySelector("[data-search-clear-target]")' not in js
    assert 'document.querySelector("[data-search-clear-button]")' not in js


def test_search_clear_button_only_clears_own_wrapper_input() -> None:
    js = _read("app/static/js/ui-search.js")

    # Per-wrapper scoping: each wrapper uses querySelector scoped to itself
    assert "wrapper.querySelector(" in js
    assert "forEach" in js


def test_search_action_preserves_other_query_params_and_drops_page() -> None:
    js = _read("app/static/js/ui-search.js")

    assert "URLSearchParams" in js
    assert 'delete("page")' in js or "delete('page')" in js
    assert "window.location" in js


def test_phase_29_migrated_master_data_pages_use_search_macro_not_inline_search() -> None:
    """Products, suppliers, members list pages must use the shared macro
    and must not duplicate inline clear/search scripts."""
    for template_path in (
        "app/templates/products/list.html",
        "app/templates/suppliers/list.html",
        "app/templates/members/list.html",
    ):
        template = _read(template_path)
        assert "ui.search_input(" in template, (
            f"{template_path} must call shared search_input macro"
        )
        # No inline data-search-clear-wrapper in migrated pages
        assert 'data-search-clear-wrapper' not in template, (
            f"{template_path} must not inline data-search-clear-wrapper after migration"
        )


def test_phase_29_migrated_filter_pages_use_search_macro_not_inline_search() -> None:
    """Promotions, inventory report, sales list must use the shared macro."""
    for template_path in (
        "app/templates/promotions/list.html",
        "app/templates/reports/inventory.html",
        "app/templates/sales/list.html",
    ):
        template = _read(template_path)
        assert "ui.search_input(" in template, (
            f"{template_path} must call shared search_input macro"
        )
        assert 'data-search-clear-wrapper' not in template, (
            f"{template_path} must not inline data-search-clear-wrapper after migration"
        )


def test_phase_28_help_and_manual_acceptance_copy_is_current() -> None:
    help_panel = _read("app/templates/help/panel.html")
    help_service = _read("app/services/help_service.py")
    seed_sql = _read("sql/004_helpdoc_seed.sql")
    checklist = _read("docs/verification-checklist.md")
    quickstart = _read("specs/001-supermarket-system/quickstart.md")

    assert "help_data.displayName" in help_panel
    assert "help_data.moduleName" in help_panel
    assert "SQL 已覆盖" not in help_panel
    assert "SQL 缺失" not in help_panel

    assert "库存动作" in seed_sql
    assert "维护商品状态、批次日期和库存信息" not in seed_sql
    assert "按员工、会员、状态" in seed_sql
    assert "自己的业务订单" not in seed_sql
    assert "编号、姓名、手机号" in seed_sql
    assert "页面为紧凑摘要" in seed_sql
    assert "页面为紧凑摘要" in help_service

    for document in (checklist, quickstart):
        assert "Phase 28" in document
        assert "390px" in document
        assert "/system/database-maintenance" in document
