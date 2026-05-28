# Remove Duplicate Back Buttons on Edit Pages — Design

## Problem

All 6 edit form pages display two "返回" (back) buttons:
- One in the page header top-right, rendered by the shared `page_header` macro
- One in the form-bottom action bar, hand-written in each template

This is visual noise and poor UX — users see two identical navigation controls on the same page.

## Root Cause

The shared `page_header` macro (`app/templates/shared/ui.html:3-28`) accepts a `back_href` parameter and renders a back button when it's truthy. Every edit template passes `back_href=...` into this macro.

At the same time, every edit template's form has a `<div class="ui-action-bar">` at the bottom containing its own `<a class="btn btn-outline-secondary" href="...">返回</a>` — a pattern that predates the `back_href` feature in `page_header`.

These two are independent, never coordinated, and both fire unconditionally — hence the duplication.

## Affected Pages (6 templates)

| # | Template | Header `back_href` | Bottom back button |
|---|----------|-------------------|-------------------|
| 1 | `products/form.html` | `url_for('products.list_products')` | L105, same target |
| 2 | `products/batch_form.html` | `url_for('products.list_products')` | L152 + L220, same target (mutually exclusive: `{% if batch %}` / `{% else %}`) |
| 3 | `members/form.html` | `url_for('members.list_members')` | L68, same target |
| 4 | `staff/form.html` | `url_for('staff.list_staff')` | L135, same target |
| 5 | `suppliers/form.html` | `url_for('suppliers.list_suppliers')` | L79, same target |
| 6 | `promotions/form.html` | `back_url or url_for('promotions.list_promotions')` | L131, uses `back_url` conditionally — **needs fallback fix** |

## Unaffected Pages

- `inventory/shelf_edit.html` — uses a custom inline header, only one back button. Leave as-is.
- All list pages, detail pages, reports, POS, auth, dashboard — use `page_header` with `back_href` correctly as their sole back navigation.

## Decision: Retain Form-Bottom, Remove Header

**Chosen approach:** Remove `back_href` from `page_header()` calls; keep the form-bottom back button.

**Rationale:**
1. The form action bar (`ui-action-bar`) is the user's final decision point — "返回" and "保存" naturally pair as the two actions after filling a form.
2. Users who scroll to the bottom shouldn't need to scroll back up to navigate away.
3. The `page_header` back button is useful on list/detail/report pages — but on edit forms it competes with the action bar.

## Implementation

### A. Remove `back_href` from 6 edit templates' page_header calls

Remove the `back_href=...` line from the `page_header()` call in each of the 6 templates. The `page_header` macro already handles empty `back_href` gracefully (line 21: `{% if back_href %}`), so no macro change is needed.

After removal, Jinja2 syntax remains valid in all 6 files — removing a keyword argument from a function call leaves valid trailing commas.

### B. Fix promotions/form.html bottom back button fallback

The promotions bottom back button (L130-134) is currently conditional on `{% if back_url %}` and renders an empty `<span></span>` placeholder when `back_url` is falsy. After removing the header `back_href`, this would leave the page with no back button in edge cases.

**Fix:** Replace the conditional block with a single always-visible back button that falls back to `url_for('promotions.list_promotions')`:

```diff
-{% if back_url %}
-<a class="btn btn-outline-secondary" href="{{ back_url }}">返回</a>
-{% else %}
-<span></span>
-{% endif %}
+<a class="btn btn-outline-secondary" href="{{ back_url if back_url else url_for('promotions.list_promotions') }}">返回</a>
```

### Do NOT modify

- `app/templates/shared/ui.html` — the macro stays as-is
- `app/templates/inventory/shelf_edit.html` — already has one back button, not broken
- All form-bottom back buttons in products, members, staff, suppliers — unchanged
- `products/batch_form.html` L152 and L220 — mutually exclusive (`{% if batch %}` / `{% else %}`), keep both

### Verification

```bash
# Confirm no back_href in any edit form template
rg -n "back_href" app/templates/products/form.html \
  app/templates/products/batch_form.html \
  app/templates/members/form.html \
  app/templates/staff/form.html \
  app/templates/suppliers/form.html \
  app/templates/promotions/form.html
# Expected: no output

# Confirm non-edit pages still use back_href (no regression)
rg -l "back_href" app/templates/
# Expected: list, detail, report pages only (not the 6 edit templates above)
```

### Files Changed

| File | Change |
|------|--------|
| `app/templates/products/form.html` | Delete 1 line (`back_href=...`) |
| `app/templates/products/batch_form.html` | Delete 1 line (`back_href=...`) |
| `app/templates/members/form.html` | Delete 1 line (`back_href=...`) |
| `app/templates/staff/form.html` | Delete 1 line (`back_href=...`) |
| `app/templates/suppliers/form.html` | Delete 1 line (`back_href=...`) |
| `app/templates/promotions/form.html` | Delete 1 line (`back_href=...`) + fix bottom back button fallback |
| `app/templates/shared/ui.html` | **No change** |

**6 files modified. 6 lines deleted, 1 bottom button hardened.**
