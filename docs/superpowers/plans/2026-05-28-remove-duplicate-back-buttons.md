# Remove Duplicate Back Buttons from Edit Pages — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Remove duplicate "返回" (back) buttons from 6 edit form pages by deleting the `back_href` parameter from each page's `page_header()` call, leaving only the form-bottom back button. For promotions, additionally harden the bottom back button with a fallback URL.

**Architecture:** All 6 edit pages call `ui.page_header()` with `back_href=...` which renders a back button in the page top-right. Each page also has a back button inside its form's `ui-action-bar` at the bottom. The fix: remove the `back_href` parameter from each `page_header()` call. The `page_header` macro in `shared/ui.html` already skips rendering when `back_href` is empty (line 21: `{% if back_href %}`), so no macro change is needed. Form-bottom back buttons remain untouched (except promotions which gets a fallback fix).

**Tech Stack:** Jinja2 templates, Flask, Bootstrap 5

---

### Task 1: Remove `back_href` from product edit page

**Files:**
- Modify: `app/templates/products/form.html:8`

- [ ] **Step 1: Delete the `back_href` line**

In `app/templates/products/form.html`, remove line 8:

```diff
 {{ ui.page_header(
   "编辑商品" if product else "新增商品",
   "维护供应商、状态、名称、单位、零售价和分类等商品主数据。",
-  back_href=url_for('products.list_products'),
   icon_name="products"
 ) }}
```

The resulting `page_header()` call has a trailing comma on the subtitle line, which is valid Jinja2.

- [ ] **Step 2: Verify bottom back button is intact**

Confirm line ~105 still contains:
```html
<a class="btn btn-outline-secondary" href="{{ url_for('products.list_products') }}">返回</a>
```

- [ ] **Step 3: Commit**

```bash
git add app/templates/products/form.html
git commit -m "fix: remove duplicate top-right back button from product edit page"
```

---

### Task 2: Remove `back_href` from batch edit page

**Files:**
- Modify: `app/templates/products/batch_form.html:9`

- [ ] **Step 1: Delete the `back_href` line**

In `app/templates/products/batch_form.html`, remove line 9:

```diff
 {{ ui.page_header(
   page_title,
   "维护批次生产日期、到期日期和采购价；库存与货位只通过库存作业变更。",
-  back_href=url_for('products.list_products'),
   icon_name="batch"
 ) }}
```

- [ ] **Step 2: Verify both bottom back buttons are intact**

This page has two forms inside mutually exclusive `{% if batch %}` / `{% else %}` blocks — only one is visible at a time. Confirm lines ~152 and ~220 each still contain:
```html
<a class="btn btn-outline-secondary" href="{{ url_for('products.list_products') }}">返回</a>
```

- [ ] **Step 3: Commit**

```bash
git add app/templates/products/batch_form.html
git commit -m "fix: remove duplicate top-right back button from batch edit page"
```

---

### Task 3: Remove `back_href` from member edit page

**Files:**
- Modify: `app/templates/members/form.html:9`

- [ ] **Step 1: Delete the `back_href` line**

In `app/templates/members/form.html`, remove line 9:

```diff
 {{ ui.page_header(
   "编辑会员" if member else "新增会员",
   "维护会员资料，等级由积分规则集中计算。",
-  back_href=url_for('members.list_members'),
   icon_name="members"
 ) }}
```

- [ ] **Step 2: Verify bottom back button is intact**

Confirm line ~68 still contains:
```html
<a class="btn btn-outline-secondary" href="{{ url_for('members.list_members') }}">返回</a>
```

- [ ] **Step 3: Commit**

```bash
git add app/templates/members/form.html
git commit -m "fix: remove duplicate top-right back button from member edit page"
```

---

### Task 4: Remove `back_href` from staff edit page

**Files:**
- Modify: `app/templates/staff/form.html:8`

- [ ] **Step 1: Delete the `back_href` line**

In `app/templates/staff/form.html`, remove line 8:

```diff
 {{ ui.page_header(
   "新增员工" if form_mode == "create" else "编辑员工 " ~ staff_member.staff_id,
   "维护员工账号、角色、在职状态和联系方式。",
-  back_href=url_for('staff.list_staff'),
   icon_name="staff"
 ) }}
```

- [ ] **Step 2: Verify bottom back button is intact**

Confirm line ~135 still contains:
```html
<a class="btn btn-outline-secondary" href="{{ url_for('staff.list_staff') }}">返回</a>
```

- [ ] **Step 3: Commit**

```bash
git add app/templates/staff/form.html
git commit -m "fix: remove duplicate top-right back button from staff edit page"
```

---

### Task 5: Remove `back_href` from supplier edit page

**Files:**
- Modify: `app/templates/suppliers/form.html:8`

- [ ] **Step 1: Delete the `back_href` line**

In `app/templates/suppliers/form.html`, remove line 8:

```diff
 {{ ui.page_header(
   "编辑供应商" if supplier else "新增供应商",
   "维护公司名称、联系人、联系电话、地址和经营状态。",
-  back_href=url_for('suppliers.list_suppliers'),
   icon_name="supplier"
 ) }}
```

- [ ] **Step 2: Verify bottom back button is intact**

Confirm line ~79 still contains:
```html
<a class="btn btn-outline-secondary" href="{{ url_for('suppliers.list_suppliers') }}">返回</a>
```

- [ ] **Step 3: Commit**

```bash
git add app/templates/suppliers/form.html
git commit -m "fix: remove duplicate top-right back button from supplier edit page"
```

---

### Task 6: Remove `back_href` from promotion edit page + harden bottom back button

**Files:**
- Modify: `app/templates/promotions/form.html:9` (delete `back_href`)
- Modify: `app/templates/promotions/form.html:130-134` (replace conditional back button with always-visible fallback)

- [ ] **Step 1: Delete the `back_href` line**

In `app/templates/promotions/form.html`, remove line 9:

```diff
 {{ ui.page_header(
   form_title or "新增促销策略",
   "维护策略的优惠类型、适用范围、生效时间和状态。",
-  back_href=back_url if back_url else url_for('promotions.list_promotions'),
   icon_name="promotions"
 ) }}
```

- [ ] **Step 2: Replace conditional bottom back button with always-visible fallback**

Replace lines 130-134:

```diff
-          {% if back_url %}
-          <a class="btn btn-outline-secondary" href="{{ back_url }}">返回</a>
-          {% else %}
-          <span></span>
-          {% endif %}
+          <a class="btn btn-outline-secondary" href="{{ back_url if back_url else url_for('promotions.list_promotions') }}">返回</a>
```

**Why:** The route handler (`app/blueprints/promotions/routes.py:187,201`) always passes `back_url`, but the template was conditionally hiding the button when `back_url` was falsy. After removing the header `back_href`, this code path would leave the page with zero back buttons. The fix makes the back button always visible with a defensive fallback to the promotions list page.

- [ ] **Step 3: Commit**

```bash
git add app/templates/promotions/form.html
git commit -m "fix: remove duplicate top-right back button from promotion edit page, harden bottom back button fallback"
```

---

### Task 7: Verification

- [ ] **Step 1: Confirm no `back_href` remains in any edit form template**

```bash
rg -n "back_href" \
  app/templates/products/form.html \
  app/templates/products/batch_form.html \
  app/templates/members/form.html \
  app/templates/staff/form.html \
  app/templates/suppliers/form.html \
  app/templates/promotions/form.html
```

Expected: **no output** (no matches).

- [ ] **Step 2: Confirm `back_href` still used in non-edit pages (no regression)**

```bash
rg -l "back_href" app/templates/
```

Expected output: list pages, detail pages, reports — but NOT any of the 6 edit form templates.

- [ ] **Step 3: Spot-check each edit page in the browser**

```bash
python run.py
```

Visit each of the 6 edit pages and confirm:
- No "返回" button in the top-right page header area
- One "返回" button in the form-bottom action bar
- "保存" (or equivalent submit) button is present and functional
- Clicking "返回" navigates to the correct list/detail page
- For `promotions/form.html`: back button always visible regardless of `back_url` value

- [ ] **Step 4: Commit any follow-up fixes if needed**

```bash
git status
```

---

### Summary

| File | Change |
|------|--------|
| `app/templates/products/form.html` | Delete 1 line (`back_href=...`) |
| `app/templates/products/batch_form.html` | Delete 1 line (`back_href=...`) |
| `app/templates/members/form.html` | Delete 1 line (`back_href=...`) |
| `app/templates/staff/form.html` | Delete 1 line (`back_href=...`) |
| `app/templates/suppliers/form.html` | Delete 1 line (`back_href=...`) |
| `app/templates/promotions/form.html` | Delete 1 line (`back_href=...`) + replace conditional bottom back button with fallback |
| `app/templates/shared/ui.html` | **No change** |

**6 files modified. 6 lines deleted, 1 bottom button hardened.**
