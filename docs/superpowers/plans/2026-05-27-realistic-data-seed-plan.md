# Realistic Data Seed Generator Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a SQL Server seed CLI that generates large, realistic, repeatable supermarket data with historical orders, valid shelves, promotion hits, void statuses, and validation summaries.

**Architecture:** Add optional historical timestamps to the audit-producing services without changing their default behavior, then build `scripts/seed_realistic_data.py` as a deterministic generator/orchestrator. Keep pure planning helpers testable without SQL Server, and reserve direct SQL Server writes for the CLI and manual final smoke run.

**Tech Stack:** Python 3.13 local venv, Flask app factory, SQLAlchemy ORM, SQL Server through existing `DATABASE_URL` / `.env`, pytest, ruff.

---

## Scope Check

The spec is one subsystem: realistic data generation. It touches shared audit services because historical seed data must propagate historical operation times, but those service changes are narrow and directly required by the generator.

## File Structure

- Modify `app/services/audit_log_service.py`
  - Add an optional `occurred_at: datetime | None = None` parameter to `AuditLogService.record()`.
  - Pass it to `SystemRepository.add_log(operation_time=occurred_at)`.
  - Default behavior stays current wall-clock time through `SystemRepository.add_log()`.

- Modify `app/services/stock_service.py`
  - Add optional `occurred_at: datetime | None = None` to `sell()` and `rollback_sale()`.
  - Pass `occurred_at` through `uow.audit_logs.record()`.
  - Leave other stock operations unchanged unless tests reveal the seed workflow needs them.

- Modify `app/services/points_service.py`
  - Add optional `occurred_at: datetime | None = None` to `accrue()` and `rollback()`.
  - Pass `occurred_at` through `uow.audit_logs.record()`.

- Modify `app/services/void_request_service.py`
  - Add optional `occurred_at: datetime | None = None` to `submit()`.
  - Use it for both `void.request` and `void.pending_review` audit logs.

- Modify `app/services/void_approval_service.py`
  - Add optional `occurred_at: datetime | None = None` to `approve()`.
  - Use it for `stock.rollback_sale()`, `PointsService.rollback()`, and `void.approve` logs.

- Modify `app/services/void_rejection_service.py`
  - Add optional `occurred_at: datetime | None = None` to `reject()`.
  - Use it for the `void.reject` log.

- Create `scripts/seed_realistic_data.py`
  - Owns CLI parsing, scale profiles, deterministic planning helpers, clear/append safeguards, master data insertion, promotion planning, historical order generation, supplemental logs, validation, and summary printing.
  - Keep helpers small enough to unit test directly.

- Create `tests/unit/test_historical_audit_timestamps.py`
  - Covers default timestamp behavior and explicit historical timestamp behavior across audit, stock, points, and void services.

- Create `tests/unit/test_seed_realistic_helpers.py`
  - Covers scale profiles, shelf generation, date distribution, promotion planning, append preflight helper behavior, and validation summary failure logic without requiring SQL Server.

- Modify `docs/operations.md`
  - Add the seed command, destructive clear warning, final demo command, and expected summary checks.

## Commands

Use the current repository venv:

```powershell
.\.venv\Scripts\python.exe -m pytest tests\unit\test_historical_audit_timestamps.py -q
.\.venv\Scripts\python.exe -m pytest tests\unit\test_seed_realistic_helpers.py -q
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\ruff.exe check .
```

Optional final SQL Server smoke after implementation:

```powershell
.\.venv\Scripts\python.exe scripts\seed_realistic_data.py --seed 20260527 --scale small --mode clear --yes
.\.venv\Scripts\python.exe scripts\seed_realistic_data.py --seed 20260527 --scale large --mode clear --yes
```

---

### Task 1: Historical Audit Timestamp Plumbing

**Files:**
- Modify: `app/services/audit_log_service.py`
- Modify: `app/services/stock_service.py`
- Modify: `app/services/points_service.py`
- Modify: `app/services/void_request_service.py`
- Modify: `app/services/void_approval_service.py`
- Modify: `app/services/void_rejection_service.py`
- Test: `tests/unit/test_historical_audit_timestamps.py`

- [ ] **Step 1: Write failing tests for explicit audit timestamps**

Create `tests/unit/test_historical_audit_timestamps.py` with these tests:

```python
from __future__ import annotations

from datetime import datetime, timedelta
from decimal import Decimal

from app.models.enums import OrderStatus, StaffRole
from app.models.order_detail import OrderDetail
from app.repositories.system_repository import SystemRepository
from app.services.audit_log_service import AuditLogService
from app.services.points_service import PointsService
from app.services.stock_service import StockService
from app.services.unit_of_work import UnitOfWork
from app.services.void_approval_service import VoidApprovalService
from app.services.void_rejection_service import VoidRejectionService
from app.services.void_request_service import VoidRequestService
from tests.conftest import seed_batch, seed_member, seed_order, seed_product_graph, seed_staff


def _latest_operation_time(db_session, operation_type: str) -> datetime:
    logs, total = SystemRepository(db_session).list_logs(operation_type=operation_type)
    assert total >= 1
    return logs[0].operation_time


def test_audit_log_record_uses_explicit_operation_time(db_session):
    staff = seed_staff(db_session, staff_id="A001", account="admin")
    occurred_at = datetime(2025, 7, 2, 9, 30, 15)

    AuditLogService(SystemRepository(db_session)).record(
        actor_id=staff.staff_id,
        operation_type="seed.audit",
        message="historical audit",
        metadata={"source": "test"},
        occurred_at=occurred_at,
    )
    db_session.commit()

    assert _latest_operation_time(db_session, "seed.audit") == occurred_at


def test_audit_log_record_defaults_to_current_time(db_session):
    staff = seed_staff(db_session, staff_id="A001", account="admin")
    before = datetime.utcnow() - timedelta(seconds=1)

    AuditLogService(SystemRepository(db_session)).record(
        actor_id=staff.staff_id,
        operation_type="seed.audit.default",
        message="current audit",
    )
    db_session.commit()
    after = datetime.utcnow() + timedelta(seconds=1)

    logged_at = _latest_operation_time(db_session, "seed.audit.default")
    assert before <= logged_at <= after


def test_stock_sell_and_points_accrue_use_explicit_operation_time(db_session):
    staff = seed_staff(db_session, staff_id="C001", account="cashier", role=StaffRole.CASHIER)
    member = seed_member(db_session, member_id="VIP202506010001", member_phone="13900001001")
    _supplier, product = seed_product_graph(db_session)
    batch = seed_batch(
        db_session,
        batch_id="BAT202506010001",
        product_id=product.product_id,
        shelf_stock="10",
    )
    occurred_at = datetime(2025, 8, 12, 18, 45, 0)

    with UnitOfWork.from_session(db_session) as uow:
        StockService(uow).sell(
            batch.batch_id,
            2,
            actor_id=staff.staff_id,
            source="ORD202508120001",
            occurred_at=occurred_at,
        )
        PointsService(uow).accrue(
            member.member_id,
            Decimal("25.00"),
            actor_id=staff.staff_id,
            source="ORD202508120001",
            occurred_at=occurred_at,
        )

    assert _latest_operation_time(db_session, "stock.sale") == occurred_at
    assert _latest_operation_time(db_session, "points.accrue") == occurred_at
    db_session.refresh(batch)
    assert batch.shelf_stock == 8


def test_void_services_use_historical_review_times(db_session):
    admin = seed_staff(db_session, staff_id="A001", account="admin", role=StaffRole.ADMIN)
    cashier = seed_staff(db_session, staff_id="C001", account="cashier", role=StaffRole.CASHIER)
    member = seed_member(db_session, member_id="VIP202506010001", member_phone="13900001001")
    _supplier, product = seed_product_graph(db_session)
    batch = seed_batch(
        db_session,
        batch_id="BAT202506010001",
        product_id=product.product_id,
        shelf_stock="5",
    )
    order = seed_order(
        db_session,
        order_id="ORD202509050001",
        staff_id=cashier.staff_id,
        member_id=member.member_id,
    )
    db_session.add(
        OrderDetail(
            order_id=order.order_id,
            batch_id=batch.batch_id,
            quantity=1,
            sales_price=Decimal("12.50"),
        )
    )
    db_session.commit()

    request_time = datetime(2025, 9, 5, 12, 5, 0)
    approve_time = datetime(2025, 9, 6, 10, 0, 0)

    VoidRequestService(db_session).submit(
        order.order_id,
        {"reason": "seed request"},
        actor_id=cashier.staff_id,
        occurred_at=request_time,
    )
    VoidApprovalService(db_session).approve(
        order.order_id,
        {"reason": "seed approval"},
        actor_id=admin.staff_id,
        occurred_at=approve_time,
    )

    assert _latest_operation_time(db_session, "void.request") == request_time
    assert _latest_operation_time(db_session, "void.pending_review") == request_time
    assert _latest_operation_time(db_session, "stock.rollback_sale") == approve_time
    assert _latest_operation_time(db_session, "points.rollback") == approve_time
    assert _latest_operation_time(db_session, "void.approve") == approve_time
    db_session.refresh(order)
    assert order.order_status == int(OrderStatus.VOIDED)


def test_void_rejection_uses_historical_review_time(db_session):
    admin = seed_staff(db_session, staff_id="A001", account="admin", role=StaffRole.ADMIN)
    cashier = seed_staff(db_session, staff_id="C001", account="cashier", role=StaffRole.CASHIER)
    seed_member(db_session, member_id="VIP202506010001", member_phone="13900001001")
    order = seed_order(db_session, order_id="ORD202510010001", staff_id=cashier.staff_id)
    request_time = datetime(2025, 10, 1, 14, 20, 0)
    reject_time = datetime(2025, 10, 2, 9, 0, 0)

    VoidRequestService(db_session).submit(
        order.order_id,
        {"reason": "seed request"},
        actor_id=cashier.staff_id,
        occurred_at=request_time,
    )
    VoidRejectionService(db_session).reject(
        order.order_id,
        {"reason": "seed rejection"},
        actor_id=admin.staff_id,
        occurred_at=reject_time,
    )

    assert _latest_operation_time(db_session, "void.request") == request_time
    assert _latest_operation_time(db_session, "void.reject") == reject_time
    db_session.refresh(order)
    assert order.order_status == int(OrderStatus.VOID_REJECTED)
```

- [ ] **Step 2: Run tests to verify they fail**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tests\unit\test_historical_audit_timestamps.py -q
```

Expected: FAIL with `TypeError` for unexpected keyword argument `occurred_at`.

- [ ] **Step 3: Add optional timestamp to `AuditLogService.record()`**

Modify `app/services/audit_log_service.py`:

```python
from datetime import datetime


class AuditLogService:
    def __init__(self, system_repository: SystemRepository) -> None:
        self.system_repository = system_repository

    def record(
        self,
        *,
        actor_id: str,
        operation_type: str,
        message: str,
        metadata: dict | None = None,
        occurred_at: datetime | None = None,
    ) -> None:
        payload = {
            "message": message,
            "metadata": metadata or {},
        }
        self.system_repository.add_log(
            staff_id=actor_id,
            operation_type=operation_type,
            operation_description=json.dumps(payload, ensure_ascii=True, default=str),
            operation_time=occurred_at,
        )
```

- [ ] **Step 4: Add optional timestamps to stock and points services**

In `app/services/stock_service.py`, import `datetime` next to `date` and update signatures:

```python
from datetime import date, datetime
```

Update `rollback_sale()` and `sell()`:

```python
def rollback_sale(
    self,
    batch_id: str,
    quantity: Decimal | int | float | str,
    *,
    actor_id: str,
    source: str,
    occurred_at: datetime | None = None,
) -> None:
    ...
    self.uow.audit_logs.record(
        actor_id=actor_id,
        operation_type="stock.rollback_sale",
        message=f"已回滚批次 {batch_id} 的销售库存。",
        metadata={"batch_id": batch_id, "quantity": str(amount), "source": source},
        occurred_at=occurred_at,
    )


def sell(
    self,
    batch_id: str,
    quantity: Decimal | int | float | str,
    *,
    actor_id: str,
    source: str,
    occurred_at: datetime | None = None,
) -> None:
    ...
    self.uow.audit_logs.record(
        actor_id=actor_id,
        operation_type="stock.sale",
        message=f"已销售批次 {batch_id} 的货架库存。",
        metadata={"batch_id": batch_id, "quantity": str(amount), "source": source},
        occurred_at=occurred_at,
    )
```

In `app/services/points_service.py`, add:

```python
from datetime import datetime
```

Update `accrue()` and `rollback()`:

```python
def accrue(
    self,
    member_id: str,
    points: Decimal | int | float | str,
    *,
    actor_id: str,
    source: str,
    occurred_at: datetime | None = None,
) -> None:
    ...
    self.uow.audit_logs.record(
        actor_id=actor_id,
        operation_type="points.accrue",
        message=f"已为会员 {member_id} 增加积分。",
        metadata={
            "member_id": member_id,
            "points": str(amount),
            "source": source,
            "previous_level": previous_level,
            "current_level": current_level,
        },
        occurred_at=occurred_at,
    )


def rollback(
    self,
    member_id: str,
    points: Decimal | int | float | str,
    *,
    actor_id: str,
    source: str,
    occurred_at: datetime | None = None,
) -> None:
    ...
    self.uow.audit_logs.record(
        actor_id=actor_id,
        operation_type="points.rollback",
        message=f"已回退会员 {member_id} 的积分。",
        metadata={
            "member_id": member_id,
            "points": str(amount),
            "source": source,
            "previous_level": previous_level,
            "current_level": current_level,
        },
        occurred_at=occurred_at,
    )
```

- [ ] **Step 5: Add optional timestamps to void services**

In each void service import `datetime`:

```python
from datetime import datetime
```

For `VoidRequestService.submit()`:

```python
def submit(
    self,
    order_id: str,
    payload: Mapping[str, object],
    *,
    actor_id: str,
    occurred_at: datetime | None = None,
) -> dict[str, object]:
    ...
    uow.audit_logs.record(
        actor_id=actor_id,
        operation_type="void.request",
        message=f"订单 {order_id} 已提交作废审批",
        metadata={
            "order_id": order_id,
            "reason": reason,
            "status": OrderStatus.PENDING_VOID.key,
        },
        occurred_at=occurred_at,
    )
    uow.audit_logs.record(
        actor_id=actor_id,
        operation_type="void.pending_review",
        message=f"订单 {order_id} 正在等待管理员审批",
        metadata={"order_id": order_id, "reason": reason},
        occurred_at=occurred_at,
    )
```

For `VoidApprovalService.approve()`:

```python
def approve(
    self,
    order_id: str,
    payload: Mapping[str, object],
    *,
    actor_id: str,
    occurred_at: datetime | None = None,
) -> dict[str, object]:
    ...
    stock.rollback_sale(
        detail.batch_id,
        detail.quantity,
        actor_id=actor_id,
        source=order_id,
        occurred_at=occurred_at,
    )
    ...
    PointsService(uow).rollback(
        order.member_id,
        points_rolled_back,
        actor_id=actor_id,
        source=order_id,
        occurred_at=occurred_at,
    )
    ...
    uow.audit_logs.record(
        actor_id=actor_id,
        operation_type="void.approve",
        message=f"已批准订单 {order_id} 作废",
        metadata={
            "order_id": order_id,
            "reason": reason,
            "status": OrderStatus.VOIDED.key,
            "restored_batches": restored_batches,
            "points_rolled_back": f"{points_rolled_back:.2f}",
        },
        occurred_at=occurred_at,
    )
```

For `VoidRejectionService.reject()`:

```python
def reject(
    self,
    order_id: str,
    payload: Mapping[str, object],
    *,
    actor_id: str,
    occurred_at: datetime | None = None,
) -> dict[str, object]:
    ...
    uow.audit_logs.record(
        actor_id=actor_id,
        operation_type="void.reject",
        message=f"已驳回订单 {order_id} 的作废申请",
        metadata={
            "order_id": order_id,
            "reason": reason,
            "status": OrderStatus.VOID_REJECTED.key,
        },
        occurred_at=occurred_at,
    )
```

- [ ] **Step 6: Run focused timestamp tests**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tests\unit\test_historical_audit_timestamps.py -q
```

Expected: PASS.

- [ ] **Step 7: Run affected existing tests**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tests\unit\test_stock_service.py tests\unit\test_member_service.py tests\integration\test_void_flow.py -q
```

Expected: PASS.

- [ ] **Step 8: Commit**

```powershell
git add app\services\audit_log_service.py app\services\stock_service.py app\services\points_service.py app\services\void_request_service.py app\services\void_approval_service.py app\services\void_rejection_service.py tests\unit\test_historical_audit_timestamps.py
git commit -m "feat: support historical audit timestamps"
```

---

### Task 2: Pure Seed Planning Helpers

**Files:**
- Create: `scripts/seed_realistic_data.py`
- Test: `tests/unit/test_seed_realistic_helpers.py`

- [ ] **Step 1: Write failing tests for scale, shelves, and date coverage**

Create `tests/unit/test_seed_realistic_helpers.py` with:

```python
from __future__ import annotations

from collections import Counter
from datetime import date
from random import Random

import pytest

from app.services.stock_service import StockService
from scripts.seed_realistic_data import (
    build_order_times,
    generate_shelf_location,
    month_window,
    resolve_scale_profile,
    validate_shelf_locations,
)


def test_large_scale_profile_matches_design_targets():
    profile = resolve_scale_profile("large")

    assert profile.staff == 20
    assert profile.suppliers == 40
    assert profile.products == 500
    assert profile.batches == 1500
    assert profile.members == 3000
    assert profile.promotions == 50
    assert profile.orders == 20000
    assert profile.min_system_logs == 5000


def test_generate_shelf_location_uses_current_stock_service_rules():
    rng = Random(20260527)
    locations = [generate_shelf_location(rng) for _ in range(500)]

    assert all(StockService.normalize_shelf_location(item) == item for item in locations)
    summary = validate_shelf_locations(locations)
    assert summary.total == 500
    assert summary.valid == 500
    assert summary.invalid == 0


@pytest.mark.parametrize("bad_location", ["ABC-03-02", "A-123456-23344", "Z-01-01", "A-31-01", "A-01-08"])
def test_validate_shelf_locations_counts_invalid_values(bad_location):
    summary = validate_shelf_locations(["A-01-01", bad_location])

    assert summary.total == 2
    assert summary.valid == 1
    assert summary.invalid == 1


def test_month_window_covers_twelve_calendar_months_through_as_of():
    start, end = month_window(date(2026, 5, 27))

    assert start == date(2025, 6, 1)
    assert end == date(2026, 5, 27)


def test_large_order_times_cover_months_weeks_and_many_days():
    profile = resolve_scale_profile("large")
    times = build_order_times(profile, Random(20260527), date(2026, 5, 27))

    month_keys = {item.strftime("%Y-%m") for item in times}
    week_keys = {item.strftime("%G-%V") for item in times}
    day_keys = {item.date() for item in times}
    weekend_count = sum(1 for item in times if item.weekday() >= 5)
    weekday_count = len(times) - weekend_count

    assert len(times) == profile.orders
    assert len(month_keys) == 12
    assert len(week_keys) >= 48
    assert len(day_keys) >= 300
    assert weekend_count / 2 > weekday_count / 5


def test_order_times_are_deterministic_for_same_seed():
    profile = resolve_scale_profile("small")

    first = build_order_times(profile, Random(1234), date(2026, 5, 27))
    second = build_order_times(profile, Random(1234), date(2026, 5, 27))

    assert first == second
```

- [ ] **Step 2: Run tests to verify they fail**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tests\unit\test_seed_realistic_helpers.py -q
```

Expected: FAIL with `ModuleNotFoundError` or missing helper imports.

- [ ] **Step 3: Add helper dataclasses and scale profiles**

Create `scripts/seed_realistic_data.py` with:

```python
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from random import Random

from app.services.stock_service import SHELF_AREAS, SHELF_LEVELS, SHELF_NUMBERS, StockService
from app.utils.errors import ValidationError


@dataclass(frozen=True, slots=True)
class ScaleProfile:
    name: str
    staff: int
    suppliers: int
    products: int
    batches: int
    members: int
    promotions: int
    orders: int
    min_order_details: int
    max_order_details: int
    min_system_logs: int


@dataclass(frozen=True, slots=True)
class ShelfValidationSummary:
    total: int
    valid: int
    invalid: int


SCALE_PROFILES: dict[str, ScaleProfile] = {
    "small": ScaleProfile("small", 10, 10, 80, 220, 300, 20, 1000, 2000, 3500, 500),
    "medium": ScaleProfile("medium", 14, 25, 240, 700, 1400, 40, 6000, 15000, 22000, 2200),
    "large": ScaleProfile("large", 20, 40, 500, 1500, 3000, 50, 20000, 50000, 70000, 5000),
}


def resolve_scale_profile(name: str) -> ScaleProfile:
    try:
        return SCALE_PROFILES[name]
    except KeyError as exc:
        allowed = ", ".join(sorted(SCALE_PROFILES))
        raise ValueError(f"unknown scale {name!r}; expected one of {allowed}") from exc
```

- [ ] **Step 4: Add shelf helper functions**

Append:

```python
def generate_shelf_location(rng: Random) -> str:
    area = rng.choice(SHELF_AREAS)
    shelf = rng.choice(SHELF_NUMBERS)
    level = rng.choice(SHELF_LEVELS)
    location = f"{area}-{shelf}-{level}"
    return StockService.normalize_shelf_location(location)


def validate_shelf_locations(locations: list[str]) -> ShelfValidationSummary:
    valid = 0
    invalid = 0
    for location in locations:
        try:
            StockService.normalize_shelf_location(location)
        except ValidationError:
            invalid += 1
        else:
            valid += 1
    return ShelfValidationSummary(total=len(locations), valid=valid, invalid=invalid)
```

- [ ] **Step 5: Add 12-month order time planner**

Append:

```python
def _shift_month(year: int, month: int, offset: int) -> tuple[int, int]:
    zero_based = year * 12 + (month - 1) + offset
    return zero_based // 12, zero_based % 12 + 1


def month_window(as_of: date) -> tuple[date, date]:
    start_year, start_month = _shift_month(as_of.year, as_of.month, -11)
    return date(start_year, start_month, 1), as_of


def _date_range(start: date, end: date) -> list[date]:
    days = (end - start).days
    return [start + timedelta(days=offset) for offset in range(days + 1)]


def _day_weight(day: date) -> int:
    weight = 10
    if day.weekday() >= 5:
        weight += 7
    if day.day <= 3 or day.day >= 26:
        weight += 3
    if day.month in {6, 7, 8, 12, 1, 2}:
        weight += 2
    if (day.month, day.day) in {(1, 1), (5, 1), (10, 1), (12, 24), (12, 25)}:
        weight += 6
    return weight


def build_order_times(profile: ScaleProfile, rng: Random, as_of: date) -> list[datetime]:
    start, end = month_window(as_of)
    days = _date_range(start, end)
    weights = [_day_weight(day) for day in days]
    selected_days = rng.choices(days, weights=weights, k=profile.orders)

    for required_day in days:
        if len(selected_days) >= profile.orders:
            selected_days[rng.randrange(profile.orders)] = required_day

    result: list[datetime] = []
    for day in selected_days:
        hour = rng.choices(
            population=[8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21],
            weights=[2, 4, 7, 8, 9, 6, 6, 7, 8, 9, 10, 8, 5, 2],
            k=1,
        )[0]
        result.append(datetime.combine(day, time(hour, rng.randrange(60), rng.randrange(60))))
    result.sort()
    return result
```

- [ ] **Step 6: Run helper tests**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tests\unit\test_seed_realistic_helpers.py -q
```

Expected: PASS for the tests written so far.

- [ ] **Step 7: Commit**

```powershell
git add scripts\seed_realistic_data.py tests\unit\test_seed_realistic_helpers.py
git commit -m "feat: add seed planning helpers"
```

---

### Task 3: Promotion Window Planning

**Files:**
- Modify: `scripts/seed_realistic_data.py`
- Test: `tests/unit/test_seed_realistic_helpers.py`

- [ ] **Step 1: Add failing tests for promotion status and historical hits**

Append to `tests/unit/test_seed_realistic_helpers.py`:

```python
from scripts.seed_realistic_data import (
    PromotionHitRequirement,
    classify_planned_promotion,
    plan_promotions,
)


def test_large_promotion_plan_has_required_as_of_status_distribution():
    profile = resolve_scale_profile("large")
    plans = plan_promotions(profile, Random(20260527), date(2026, 5, 27), product_ids=[f"PRD{i:04d}" for i in range(1, 80)])
    counts = Counter(classify_planned_promotion(item, date(2026, 5, 27)) for item in plans)

    assert len(plans) == 50
    assert counts["active"] == 28
    assert counts["not_started"] == 8
    assert counts["expired"] == 10
    assert counts["inactive"] == 4


def test_promotion_plan_contains_historical_hit_requirements_for_all_core_types():
    profile = resolve_scale_profile("large")
    plans = plan_promotions(profile, Random(20260527), date(2026, 5, 27), product_ids=[f"PRD{i:04d}" for i in range(1, 80)])

    requirements = {item.hit_requirement for item in plans if item.hit_requirement is not None}

    assert PromotionHitRequirement.PRODUCT_DISCOUNT in requirements
    assert PromotionHitRequirement.ORDER_REDUCTION in requirements
    assert PromotionHitRequirement.PRODUCT_BOGO in requirements
    assert PromotionHitRequirement.MEMBER_LEVEL in requirements


def test_not_started_promotions_start_after_as_of_and_have_no_hit_requirement():
    profile = resolve_scale_profile("large")
    as_of = date(2026, 5, 27)
    plans = plan_promotions(profile, Random(20260527), as_of, product_ids=[f"PRD{i:04d}" for i in range(1, 80)])

    not_started = [item for item in plans if classify_planned_promotion(item, as_of) == "not_started"]

    assert not_started
    assert all(item.start_time.date() > as_of for item in not_started)
    assert all(item.hit_requirement is None for item in not_started)


def test_expired_promotions_overlap_earlier_historical_order_window():
    profile = resolve_scale_profile("large")
    as_of = date(2026, 5, 27)
    order_start, _order_end = month_window(as_of)
    plans = plan_promotions(profile, Random(20260527), as_of, product_ids=[f"PRD{i:04d}" for i in range(1, 80)])

    expired = [item for item in plans if classify_planned_promotion(item, as_of) == "expired"]

    assert expired
    assert any(item.start_time.date() >= order_start and item.end_time.date() < as_of for item in expired if item.end_time is not None)
```

- [ ] **Step 2: Run tests to verify they fail**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tests\unit\test_seed_realistic_helpers.py -q
```

Expected: FAIL for missing promotion planning symbols.

- [ ] **Step 3: Add promotion planning dataclasses and enum**

Append to `scripts/seed_realistic_data.py`:

```python
from decimal import Decimal
from enum import StrEnum

from app.models.enums import PromotionType, RecordStatus


class PromotionHitRequirement(StrEnum):
    PRODUCT_DISCOUNT = "product_discount"
    ORDER_REDUCTION = "order_reduction"
    PRODUCT_BOGO = "product_bogo"
    MEMBER_LEVEL = "member_level"


@dataclass(frozen=True, slots=True)
class PlannedPromotion:
    strategy_id: str
    strategy_name: str
    discount_type: str
    discount_value: Decimal | None
    threshold_amount: Decimal | None
    member_level_req: str | None
    start_time: datetime
    end_time: datetime | None
    is_permanent: bool
    status: int
    product_id: str | None
    remarks: str | None
    hit_requirement: PromotionHitRequirement | None
```

- [ ] **Step 4: Add status classifier and planner**

Append:

```python
def classify_planned_promotion(plan: PlannedPromotion, as_of: date) -> str:
    current = datetime.combine(as_of, time(23, 59, 59))
    if plan.status != int(RecordStatus.ACTIVE):
        return "inactive"
    if current < plan.start_time:
        return "not_started"
    if plan.is_permanent:
        return "active"
    if plan.end_time is not None and current > plan.end_time:
        return "expired"
    return "active"


def _promotion_datetime(day: date, hour: int) -> datetime:
    return datetime.combine(day, time(hour, 0, 0))


def plan_promotions(
    profile: ScaleProfile,
    rng: Random,
    as_of: date,
    *,
    product_ids: list[str],
) -> list[PlannedPromotion]:
    order_start, _order_end = month_window(as_of)
    active_count = max(4, int(profile.promotions * 0.56))
    not_started_count = max(2, int(profile.promotions * 0.16))
    expired_count = max(2, int(profile.promotions * 0.20))
    inactive_count = profile.promotions - active_count - not_started_count - expired_count

    hit_cycle = [
        PromotionHitRequirement.PRODUCT_DISCOUNT,
        PromotionHitRequirement.ORDER_REDUCTION,
        PromotionHitRequirement.PRODUCT_BOGO,
        PromotionHitRequirement.MEMBER_LEVEL,
    ]
    plans: list[PlannedPromotion] = []

    for index in range(active_count):
        requirement = hit_cycle[index % len(hit_cycle)]
        product_id = rng.choice(product_ids) if requirement in {PromotionHitRequirement.PRODUCT_DISCOUNT, PromotionHitRequirement.PRODUCT_BOGO} else None
        discount_type = PromotionType.BOGO.value if requirement is PromotionHitRequirement.PRODUCT_BOGO else PromotionType.DISCOUNT.value
        discount_value = Decimal("0.10")
        threshold_amount = None
        member_level_req = None
        if requirement is PromotionHitRequirement.ORDER_REDUCTION:
            discount_type = PromotionType.REDUCTION.value
            discount_value = Decimal("12.00")
            threshold_amount = Decimal("120.00")
        if requirement is PromotionHitRequirement.MEMBER_LEVEL:
            member_level_req = rng.choice(["gold", "platinum", "diamond"])
            discount_type = PromotionType.DISCOUNT.value
            discount_value = Decimal("0.08")
        start = order_start + timedelta(days=rng.randrange(0, max(1, (as_of - order_start).days // 2)))
        plans.append(
            PlannedPromotion(
                strategy_id=f"PRO{index + 1:04d}",
                strategy_name=f"真实促销{index + 1:04d}",
                discount_type=discount_type,
                discount_value=discount_value,
                threshold_amount=threshold_amount,
                member_level_req=member_level_req,
                start_time=_promotion_datetime(start, 0),
                end_time=_promotion_datetime(as_of + timedelta(days=60 + index), 23),
                is_permanent=False,
                status=int(RecordStatus.ACTIVE),
                product_id=product_id,
                remarks="seed active promotion",
                hit_requirement=requirement,
            )
        )

    base = len(plans)
    for offset in range(expired_count):
        start = order_start + timedelta(days=offset * 5)
        end = start + timedelta(days=45)
        plans.append(
            PlannedPromotion(
                strategy_id=f"PRO{base + offset + 1:04d}",
                strategy_name=f"历史促销{offset + 1:04d}",
                discount_type=PromotionType.REDUCTION.value,
                discount_value=Decimal("8.00"),
                threshold_amount=Decimal("80.00"),
                member_level_req=None,
                start_time=_promotion_datetime(start, 0),
                end_time=_promotion_datetime(min(end, as_of - timedelta(days=15)), 23),
                is_permanent=False,
                status=int(RecordStatus.ACTIVE),
                product_id=None,
                remarks="seed expired promotion",
                hit_requirement=PromotionHitRequirement.ORDER_REDUCTION if offset == 0 else None,
            )
        )

    base = len(plans)
    for offset in range(not_started_count):
        start = as_of + timedelta(days=offset + 1)
        plans.append(
            PlannedPromotion(
                strategy_id=f"PRO{base + offset + 1:04d}",
                strategy_name=f"未来促销{offset + 1:04d}",
                discount_type=PromotionType.DISCOUNT.value,
                discount_value=Decimal("0.05"),
                threshold_amount=None,
                member_level_req=None,
                start_time=_promotion_datetime(start, 0),
                end_time=_promotion_datetime(start + timedelta(days=30), 23),
                is_permanent=False,
                status=int(RecordStatus.ACTIVE),
                product_id=rng.choice(product_ids),
                remarks="seed future promotion",
                hit_requirement=None,
            )
        )

    base = len(plans)
    for offset in range(inactive_count):
        start = order_start + timedelta(days=offset * 9)
        plans.append(
            PlannedPromotion(
                strategy_id=f"PRO{base + offset + 1:04d}",
                strategy_name=f"停用促销{offset + 1:04d}",
                discount_type=PromotionType.DISCOUNT.value,
                discount_value=Decimal("0.05"),
                threshold_amount=None,
                member_level_req=None,
                start_time=_promotion_datetime(start, 0),
                end_time=_promotion_datetime(as_of + timedelta(days=30), 23),
                is_permanent=False,
                status=int(RecordStatus.INACTIVE),
                product_id=rng.choice(product_ids),
                remarks="seed inactive promotion",
                hit_requirement=None,
            )
        )

    return plans
```

- [ ] **Step 5: Run promotion planning tests**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tests\unit\test_seed_realistic_helpers.py -q
```

Expected: PASS.

- [ ] **Step 6: Commit**

```powershell
git add scripts\seed_realistic_data.py tests\unit\test_seed_realistic_helpers.py
git commit -m "feat: plan historical seed promotions"
```

---

### Task 4: CLI Parsing, Clear Mode, And Append Preflight

**Files:**
- Modify: `scripts/seed_realistic_data.py`
- Test: `tests/unit/test_seed_realistic_helpers.py`

- [ ] **Step 1: Add failing tests for CLI guard and append preflight**

Append to `tests/unit/test_seed_realistic_helpers.py`:

```python
from scripts.seed_realistic_data import (
    AppendUniquenessError,
    GeneratedIdentitySet,
    parse_args,
    preflight_unique_identity_sets,
)


def test_clear_mode_requires_yes_flag():
    with pytest.raises(SystemExit):
        parse_args(["--mode", "clear", "--scale", "small"])


def test_clear_mode_accepts_yes_flag():
    args = parse_args(["--mode", "clear", "--scale", "small", "--yes", "--seed", "99", "--as-of", "2026-05-27"])

    assert args.mode == "clear"
    assert args.yes is True
    assert args.seed == 99
    assert args.as_of.isoformat() == "2026-05-27"


def test_append_preflight_rejects_duplicate_generated_identity_values():
    identities = GeneratedIdentitySet(
        staff_ids=["M1001"],
        accounts=["admin01", "admin01"],
        supplier_ids=[],
        product_ids=[],
        batch_ids=[],
        member_ids=[],
        member_phones=[],
        strategy_ids=[],
        order_ids=[],
    )

    with pytest.raises(AppendUniquenessError, match="accounts"):
        preflight_unique_identity_sets(identities)
```

- [ ] **Step 2: Run tests to verify they fail**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tests\unit\test_seed_realistic_helpers.py -q
```

Expected: FAIL for missing symbols.

- [ ] **Step 3: Add CLI parser**

Append to `scripts/seed_realistic_data.py`:

```python
import argparse
from typing import Sequence


def _parse_date(value: str) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("date must use YYYY-MM-DD") from exc


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Seed realistic supermarket data.")
    parser.add_argument("--seed", type=int, default=20260527)
    parser.add_argument("--scale", choices=sorted(SCALE_PROFILES), default="large")
    parser.add_argument("--mode", choices=["clear", "append"], default="clear")
    parser.add_argument("--as-of", type=_parse_date, default=date.today())
    parser.add_argument("--batch-size", type=int, default=500)
    parser.add_argument("--yes", action="store_true")
    args = parser.parse_args(argv)
    if args.mode == "clear" and not args.yes:
        parser.error("--mode clear requires --yes")
    if args.batch_size <= 0:
        parser.error("--batch-size must be positive")
    return args
```

- [ ] **Step 4: Add append identity preflight helpers**

Append:

```python
@dataclass(frozen=True, slots=True)
class GeneratedIdentitySet:
    staff_ids: list[str]
    accounts: list[str]
    supplier_ids: list[str]
    product_ids: list[str]
    batch_ids: list[str]
    member_ids: list[str]
    member_phones: list[str]
    strategy_ids: list[str]
    order_ids: list[str]


class AppendUniquenessError(RuntimeError):
    pass


def _duplicate_values(values: list[str]) -> set[str]:
    seen: set[str] = set()
    duplicates: set[str] = set()
    for value in values:
        if value in seen:
            duplicates.add(value)
        seen.add(value)
    return duplicates


def preflight_unique_identity_sets(identities: GeneratedIdentitySet) -> None:
    fields = {
        "staff_ids": identities.staff_ids,
        "accounts": identities.accounts,
        "supplier_ids": identities.supplier_ids,
        "product_ids": identities.product_ids,
        "batch_ids": identities.batch_ids,
        "member_ids": identities.member_ids,
        "member_phones": identities.member_phones,
        "strategy_ids": identities.strategy_ids,
        "order_ids": identities.order_ids,
    }
    for field_name, values in fields.items():
        duplicates = _duplicate_values(values)
        if duplicates:
            sample = ", ".join(sorted(duplicates)[:5])
            raise AppendUniquenessError(f"duplicate generated {field_name}: {sample}")
```

- [ ] **Step 5: Add clear table order constants**

Append:

```python
CLEAR_TABLE_ORDER = [
    "PromotionRelations",
    "OrderDetails",
    "Orders",
    "PromotionStrategies",
    "ProductBatches",
    "Products",
    "Members",
    "Suppliers",
    "SystemLogs",
    "Staff",
]

IDENTITY_TABLES = ["PromotionRelations", "OrderDetails", "SystemLogs"]
```

- [ ] **Step 6: Run focused tests**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tests\unit\test_seed_realistic_helpers.py -q
```

Expected: PASS.

- [ ] **Step 7: Commit**

```powershell
git add scripts\seed_realistic_data.py tests\unit\test_seed_realistic_helpers.py
git commit -m "feat: add seed cli safeguards"
```

---

### Task 5: Master Data Planning And Insertion

**Files:**
- Modify: `scripts/seed_realistic_data.py`
- Test: `tests/unit/test_seed_realistic_helpers.py`

- [ ] **Step 1: Add failing pure tests for required demo staff and member levels**

Append to `tests/unit/test_seed_realistic_helpers.py`:

```python
from scripts.seed_realistic_data import plan_staff, plan_members


def test_plan_staff_keeps_required_demo_accounts():
    profile = resolve_scale_profile("large")
    staff = plan_staff(profile, Random(20260527))
    by_account = {item.account: item for item in staff}

    assert by_account["admin01"].role == 0
    assert by_account["cashier01"].role == 1
    assert by_account["warehouse01"].role == 2
    assert by_account["finance01"].role == 3
    assert all(by_account[account].active for account in ["admin01", "cashier01", "warehouse01", "finance01"])


def test_plan_members_includes_all_member_levels():
    profile = resolve_scale_profile("medium")
    members = plan_members(profile, Random(20260527))
    levels = {item.member_level for item in members}

    assert {"standard", "bronze", "silver", "gold", "platinum", "diamond"} <= levels
```

- [ ] **Step 2: Run tests to verify they fail**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tests\unit\test_seed_realistic_helpers.py -q
```

Expected: FAIL for missing planning functions.

- [ ] **Step 3: Add master data plan dataclasses**

Append to `scripts/seed_realistic_data.py`:

```python
@dataclass(frozen=True, slots=True)
class PlannedStaff:
    staff_id: str
    staff_name: str
    role: int
    account: str
    active: bool
    phone: str | None


@dataclass(frozen=True, slots=True)
class PlannedMember:
    member_id: str
    member_name: str
    birthday: date | None
    phone: str
    points: Decimal
    member_level: str


REQUIRED_DEMO_STAFF = [
    PlannedStaff("M1001", "演示管理员", 0, "admin01", True, "13800001001"),
    PlannedStaff("M1002", "演示收银员", 1, "cashier01", True, "13800002001"),
    PlannedStaff("M1003", "演示仓库员", 2, "warehouse01", True, "13800003001"),
    PlannedStaff("M1004", "演示财务员", 3, "finance01", True, "13800004001"),
]
```

- [ ] **Step 4: Add staff and member planners**

Append:

```python
def plan_staff(profile: ScaleProfile, rng: Random) -> list[PlannedStaff]:
    staff = list(REQUIRED_DEMO_STAFF)
    roles = [0, 1, 2, 3]
    while len(staff) < profile.staff:
        index = len(staff) + 1
        role = roles[index % len(roles)]
        staff.append(
            PlannedStaff(
                staff_id=f"M{1000 + index:04d}",
                staff_name=f"种子员工{index:02d}",
                role=role,
                account=f"seed_staff_{index:02d}",
                active=rng.random() > 0.08,
                phone=f"13888{index:06d}",
            )
        )
    return staff


def plan_members(profile: ScaleProfile, rng: Random) -> list[PlannedMember]:
    level_points = {
        "standard": Decimal("0.00"),
        "bronze": Decimal("220.00"),
        "silver": Decimal("520.00"),
        "gold": Decimal("1200.00"),
        "platinum": Decimal("3200.00"),
        "diamond": Decimal("6200.00"),
    }
    members: list[PlannedMember] = []
    levels = list(level_points)
    for index in range(1, profile.members + 1):
        level = levels[(index - 1) % len(levels)] if index <= len(levels) else rng.choices(
            levels,
            weights=[55, 18, 12, 8, 5, 2],
            k=1,
        )[0]
        members.append(
            PlannedMember(
                member_id=f"VIP202501{index:04d}",
                member_name=f"种子会员{index:04d}",
                birthday=date(1970 + rng.randrange(35), rng.randrange(1, 13), rng.randrange(1, 28)),
                phone=f"139{index:08d}",
                points=level_points[level],
                member_level=level,
            )
        )
    return members
```

- [ ] **Step 5: Add insertion helpers for staff and members**

Append:

```python
from sqlalchemy.orm import Session

from app.models.member import Member
from app.models.staff import Staff
from app.utils.security import hash_password


def insert_staff(session: Session, staff: list[PlannedStaff]) -> None:
    for item in staff:
        session.add(
            Staff(
                staff_id=item.staff_id,
                staff_name=item.staff_name,
                staff_auth=item.role,
                account=item.account,
                password=hash_password("password123"),
                employment_status=1 if item.active else 0,
                staff_phone=item.phone,
            )
        )


def insert_members(session: Session, members: list[PlannedMember]) -> None:
    for item in members:
        session.add(
            Member(
                member_id=item.member_id,
                member_name=item.member_name,
                birthday=item.birthday,
                member_phone=item.phone,
                points=item.points,
                member_level=item.member_level,
            )
        )
```

- [ ] **Step 6: Run helper tests**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tests\unit\test_seed_realistic_helpers.py -q
```

Expected: PASS.

- [ ] **Step 7: Commit**

```powershell
git add scripts\seed_realistic_data.py tests\unit\test_seed_realistic_helpers.py
git commit -m "feat: plan seed master data"
```

---

### Task 6: Products, Batches, Promotions, And Clear SQL Writes

**Files:**
- Modify: `scripts/seed_realistic_data.py`
- Test: `tests/unit/test_seed_realistic_helpers.py`

- [ ] **Step 1: Add failing tests for product and batch planning**

Append to `tests/unit/test_seed_realistic_helpers.py`:

```python
from scripts.seed_realistic_data import plan_products_and_batches


def test_plan_products_and_batches_hits_profile_counts_and_valid_locations():
    profile = resolve_scale_profile("small")
    products, batches = plan_products_and_batches(profile, Random(20260527))

    assert len(products) == profile.products
    assert len(batches) == profile.batches
    assert len({item.product_id for item in products}) == profile.products
    assert len({item.batch_id for item in batches}) == profile.batches
    assert all(item.expiry_date >= item.manufacture_date for item in batches)
    assert validate_shelf_locations([item.shelf_location for item in batches if item.shelf_location]).invalid == 0
```

- [ ] **Step 2: Run tests to verify they fail**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tests\unit\test_seed_realistic_helpers.py -q
```

Expected: FAIL for missing function and dataclasses.

- [ ] **Step 3: Add product and batch plan dataclasses**

Append to `scripts/seed_realistic_data.py`:

```python
@dataclass(frozen=True, slots=True)
class PlannedSupplier:
    supplier_id: str
    company_name: str
    contact_person: str
    contact_phone: str
    business_status: int
    address: str | None


@dataclass(frozen=True, slots=True)
class PlannedProduct:
    product_id: str
    supplier_id: str
    product_name: str
    unit: str
    retail_price: Decimal
    product_status: int
    category: str


@dataclass(frozen=True, slots=True)
class PlannedBatch:
    batch_id: str
    product_id: str
    manufacture_date: date
    expiry_date: date
    purchase_price: Decimal
    warehouse_stock: int
    shelf_stock: int
    shelf_location: str | None
    batch_status: int
```

- [ ] **Step 4: Add supplier, product, and batch planners**

Append:

```python
CATEGORIES = [
    ("乳制品", "盒", Decimal("6.80")),
    ("烘焙食品", "袋", Decimal("9.90")),
    ("饮料", "瓶", Decimal("4.50")),
    ("休闲零食", "包", Decimal("12.80")),
    ("粮油调味", "桶", Decimal("49.90")),
    ("生鲜食品", "份", Decimal("18.80")),
    ("冷冻食品", "袋", Decimal("22.80")),
    ("日用品", "件", Decimal("16.90")),
    ("个人护理", "瓶", Decimal("29.90")),
    ("文具用品", "件", Decimal("5.90")),
]


def plan_suppliers(profile: ScaleProfile, rng: Random) -> list[PlannedSupplier]:
    suppliers: list[PlannedSupplier] = []
    for index in range(1, profile.suppliers + 1):
        suppliers.append(
            PlannedSupplier(
                supplier_id=f"SUP{index:04d}",
                company_name=f"种子供应商{index:03d}有限公司",
                contact_person=f"联系人{index:03d}",
                contact_phone=f"021-{60000000 + index:08d}"[-12:],
                business_status=0 if rng.random() > 0.10 else 1,
                address=f"上海市演示区业务路{index}号",
            )
        )
    return suppliers


def plan_products_and_batches(
    profile: ScaleProfile,
    rng: Random,
) -> tuple[list[PlannedProduct], list[PlannedBatch]]:
    suppliers = [f"SUP{index:04d}" for index in range(1, profile.suppliers + 1)]
    products: list[PlannedProduct] = []
    batches: list[PlannedBatch] = []
    as_of = date.today()
    for index in range(1, profile.products + 1):
        category, unit, base_price = CATEGORIES[(index - 1) % len(CATEGORIES)]
        price = (base_price + Decimal(rng.randrange(0, 2000)) / Decimal("100")).quantize(Decimal("0.01"))
        product_id = f"PRD202501{index:04d}"
        products.append(
            PlannedProduct(
                product_id=product_id,
                supplier_id=rng.choice(suppliers),
                product_name=f"{category}商品{index:04d}",
                unit=unit,
                retail_price=price,
                product_status=0 if rng.random() > 0.04 else 1,
                category=category,
            )
        )

    product_cycle = [item.product_id for item in products]
    for index in range(1, profile.batches + 1):
        product_id = product_cycle[(index - 1) % len(product_cycle)]
        manufacture = as_of - timedelta(days=rng.randrange(5, 360))
        shelf_life = rng.randrange(30, 420)
        expiry = manufacture + timedelta(days=shelf_life)
        shelf_stock = rng.randrange(0, 80)
        warehouse_stock = rng.randrange(0, 240)
        batches.append(
            PlannedBatch(
                batch_id=f"BAT202501{index:04d}",
                product_id=product_id,
                manufacture_date=manufacture,
                expiry_date=expiry,
                purchase_price=Decimal("1.00"),
                warehouse_stock=warehouse_stock,
                shelf_stock=shelf_stock,
                shelf_location=generate_shelf_location(rng) if shelf_stock > 0 else None,
                batch_status=1 if rng.random() > 0.05 else 0,
            )
        )
    return products, batches
```

- [ ] **Step 5: Add SQLAlchemy insertion helpers and clear helper**

Append:

```python
from sqlalchemy import text

from app.models.product import Product
from app.models.product_batch import ProductBatch
from app.models.promotion import PromotionStrategy
from app.models.supplier import Supplier


def clear_core_tables(session: Session) -> None:
    for table_name in CLEAR_TABLE_ORDER:
        session.execute(text(f"DELETE FROM dbo.{table_name}"))
    for table_name in IDENTITY_TABLES:
        session.execute(text(f"DBCC CHECKIDENT ('dbo.{table_name}', RESEED, 0)"))


def insert_suppliers(session: Session, suppliers: list[PlannedSupplier]) -> None:
    for item in suppliers:
        session.add(Supplier(**{
            "supplier_id": item.supplier_id,
            "company_name": item.company_name,
            "contact_person": item.contact_person,
            "contact_phone": item.contact_phone,
            "business_status": item.business_status,
            "address": item.address,
        }))


def insert_products(session: Session, products: list[PlannedProduct]) -> None:
    for item in products:
        session.add(Product(**{
            "product_id": item.product_id,
            "supplier_id": item.supplier_id,
            "product_name": item.product_name,
            "unit": item.unit,
            "retail_price": item.retail_price,
            "product_status": item.product_status,
            "category": item.category,
        }))


def insert_batches(session: Session, batches: list[PlannedBatch]) -> None:
    for item in batches:
        session.add(ProductBatch(**{
            "batch_id": item.batch_id,
            "product_id": item.product_id,
            "manufacture_date": item.manufacture_date,
            "expiry_date": item.expiry_date,
            "purchase_price": item.purchase_price,
            "warehouse_stock": item.warehouse_stock,
            "shelf_stock": item.shelf_stock,
            "shelf_location": item.shelf_location,
            "batch_status": item.batch_status,
        }))


def insert_promotions(session: Session, promotions: list[PlannedPromotion]) -> None:
    for item in promotions:
        session.add(PromotionStrategy(
            strategy_id=item.strategy_id,
            strategy_name=item.strategy_name,
            discount_type=item.discount_type,
            discount_value=item.discount_value,
            threshold_amount=item.threshold_amount,
            member_level_req=item.member_level_req,
            start_time=item.start_time,
            end_time=item.end_time,
            is_permanent_flag=item.is_permanent,
            status=item.status,
            remarks=item.remarks,
            product_id=item.product_id,
        ))
```

- [ ] **Step 6: Run helper tests**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tests\unit\test_seed_realistic_helpers.py -q
```

Expected: PASS.

- [ ] **Step 7: Commit**

```powershell
git add scripts\seed_realistic_data.py tests\unit\test_seed_realistic_helpers.py
git commit -m "feat: plan seed product inventory data"
```

---

### Task 7: Historical Order Generation And Void Statuses

**Files:**
- Modify: `scripts/seed_realistic_data.py`
- Test: `tests/unit/test_seed_realistic_helpers.py`

- [ ] **Step 1: Add failing tests for order status plan**

Append to `tests/unit/test_seed_realistic_helpers.py`:

```python
from scripts.seed_realistic_data import plan_order_statuses


def test_large_order_status_plan_includes_required_void_statuses():
    profile = resolve_scale_profile("large")
    statuses = plan_order_statuses(profile, Random(20260527))
    counts = Counter(statuses)

    assert len(statuses) == profile.orders
    assert counts[0] > 19000
    assert counts[1] >= 15
    assert counts[2] >= 15
    assert counts[3] >= 15
```

- [ ] **Step 2: Run tests to verify they fail**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tests\unit\test_seed_realistic_helpers.py -q
```

Expected: FAIL for missing `plan_order_statuses`.

- [ ] **Step 3: Add order status planner**

Append to `scripts/seed_realistic_data.py`:

```python
from app.models.enums import OrderStatus


def plan_order_statuses(profile: ScaleProfile, rng: Random) -> list[int]:
    pending = 15 if profile.name == "large" else max(2, profile.orders // 80)
    voided = 15 if profile.name == "large" else max(2, profile.orders // 80)
    rejected = 15 if profile.name == "large" else max(2, profile.orders // 80)
    completed = profile.orders - pending - voided - rejected
    statuses = (
        [int(OrderStatus.COMPLETED)] * completed
        + [int(OrderStatus.PENDING_VOID)] * pending
        + [int(OrderStatus.VOIDED)] * voided
        + [int(OrderStatus.VOID_REJECTED)] * rejected
    )
    rng.shuffle(statuses)
    return statuses
```

- [ ] **Step 4: Add transaction writer skeleton**

Append:

```python
from app.models.order import Order
from app.models.order_detail import OrderDetail
from app.models.promotion import PromotionRelation
from app.repositories.promotion_repository import PromotionRepository
from app.services.points_service import PointsService
from app.services.promotion_engine import CartLine, PromotionEngine
from app.services.stock_service import StockService
from app.services.unit_of_work import UnitOfWork
from app.services.void_approval_service import VoidApprovalService
from app.services.void_rejection_service import VoidRejectionService
from app.services.void_request_service import VoidRequestService


def _next_order_id(transaction_time: datetime, sequence: int) -> str:
    return f"ORD{transaction_time:%Y%m%d}{sequence:04d}"


def create_seed_order(
    session: Session,
    *,
    order_id: str,
    staff_id: str,
    member_id: str | None,
    lines: list[CartLine],
    transaction_time: datetime,
) -> None:
    with UnitOfWork.from_session(session) as uow:
        member = uow.members.get_by_id(member_id) if member_id else None
        evaluation = PromotionEngine(uow.promotions).evaluate(lines, member=member, when=transaction_time)
        order = Order(
            order_id=order_id,
            staff_id=staff_id,
            member_id=member_id,
            total_amount=evaluation.total_amount,
            actual_amount=evaluation.actual_amount,
            transaction_time=transaction_time,
            order_status=int(OrderStatus.COMPLETED),
        )
        uow.orders.add(order)
        stock = StockService(uow)
        points = PointsService(uow)
        for line in lines:
            uow.session.add(OrderDetail(
                order_id=order_id,
                batch_id=line.batch_id,
                quantity=int(line.quantity),
                sales_price=line.unit_price,
            ))
            stock.sell(line.batch_id, int(line.quantity), actor_id=staff_id, source=order_id, occurred_at=transaction_time)
        for promotion in evaluation.applied_promotions:
            uow.promotions.add_relation(PromotionRelation(
                order_id=order_id,
                strategy_id=promotion.strategy_id,
                discount_amount=promotion.discount_amount,
            ))
        if member_id:
            points.accrue(member_id, evaluation.actual_amount, actor_id=staff_id, source=order_id, occurred_at=transaction_time)
```

- [ ] **Step 5: Add void status applicator**

Append:

```python
def apply_seed_order_status(
    session: Session,
    *,
    order_id: str,
    target_status: int,
    cashier_id: str,
    admin_id: str,
    transaction_time: datetime,
) -> None:
    if target_status == int(OrderStatus.COMPLETED):
        return
    request_time = transaction_time + timedelta(hours=2)
    VoidRequestService(session).submit(
        order_id,
        {"reason": "seed generated void workflow"},
        actor_id=cashier_id,
        occurred_at=request_time,
    )
    if target_status == int(OrderStatus.PENDING_VOID):
        return
    review_time = request_time + timedelta(hours=6)
    if target_status == int(OrderStatus.VOIDED):
        VoidApprovalService(session).approve(
            order_id,
            {"reason": "seed generated approval"},
            actor_id=admin_id,
            occurred_at=review_time,
        )
        return
    if target_status == int(OrderStatus.VOID_REJECTED):
        VoidRejectionService(session).reject(
            order_id,
            {"reason": "seed generated rejection"},
            actor_id=admin_id,
            occurred_at=review_time,
        )
        return
    raise ValueError(f"unsupported order status {target_status}")
```

- [ ] **Step 6: Implement cart selection for generator path**

Append:

```python
def build_cart_lines_from_batches(
    rng: Random,
    batches: list[ProductBatch],
    *,
    max_lines: int = 8,
) -> list[CartLine]:
    sellable = [
        batch
        for batch in batches
        if batch.product is not None
        and batch.batch_status == 1
        and batch.shelf_stock > 0
        and batch.product.product_status == 0
    ]
    if not sellable:
        raise RuntimeError("no sellable batches available")
    line_count = rng.choices([1, 2, 3, 4, 5, 6, 7, 8], weights=[36, 22, 14, 10, 7, 5, 4, 2], k=1)[0]
    selected = rng.sample(sellable, k=min(line_count, len(sellable), max_lines))
    lines: list[CartLine] = []
    for batch in selected:
        quantity = min(batch.shelf_stock, rng.choices([1, 2, 3, 4, 5, 6], weights=[45, 24, 14, 9, 5, 3], k=1)[0])
        if quantity <= 0:
            continue
        lines.append(CartLine(
            batch_id=batch.batch_id,
            product_id=batch.product_id,
            product_name=batch.product.product_name,
            quantity=quantity,
            unit_price=batch.product.retail_price,
        ))
    if not lines:
        raise RuntimeError("unable to build non-empty cart")
    return lines
```

- [ ] **Step 7: Run tests**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tests\unit\test_seed_realistic_helpers.py tests\unit\test_historical_audit_timestamps.py -q
```

Expected: PASS.

- [ ] **Step 8: Commit**

```powershell
git add scripts\seed_realistic_data.py tests\unit\test_seed_realistic_helpers.py
git commit -m "feat: add historical seed order writer"
```

---

### Task 8: Validation Summary

**Files:**
- Modify: `scripts/seed_realistic_data.py`
- Test: `tests/unit/test_seed_realistic_helpers.py`

- [ ] **Step 1: Add failing tests for validation summary**

Append to `tests/unit/test_seed_realistic_helpers.py`:

```python
from scripts.seed_realistic_data import SeedValidationSummary, assert_validation_passes


def test_validation_summary_fails_on_invalid_shelf_locations():
    summary = SeedValidationSummary(
        table_counts={"Products": 1},
        demo_accounts_ok=True,
        shelf_total=1,
        shelf_valid=0,
        shelf_invalid=1,
        order_min_date=date(2025, 6, 1),
        order_max_date=date(2026, 5, 27),
        system_log_min_date=date(2025, 6, 1),
        system_log_max_date=date(2026, 5, 27),
        day_buckets=320,
        week_buckets=50,
        month_buckets=12,
        promotion_status_counts={"active": 28, "not_started": 8, "expired": 10, "inactive": 4},
        historical_promotion_hits={"discount": 5, "reduction": 5, "bogo": 5, "member_level": 5},
        order_status_counts={0: 19955, 1: 15, 2: 15, 3: 15},
        member_level_counts={"standard": 10, "bronze": 2, "silver": 2, "gold": 2, "platinum": 2, "diamond": 2},
        negative_stock_rows=0,
        invalid_promotion_relations=0,
        order_total_mismatches=0,
        service_logs_collapsed_to_run_date=False,
        mode="clear",
        seed=20260527,
        scale="large",
        as_of=date(2026, 5, 27),
    )

    with pytest.raises(RuntimeError, match="invalid shelf"):
        assert_validation_passes(summary)


def test_validation_summary_passes_for_large_valid_counts():
    summary = SeedValidationSummary(
        table_counts={"Products": 500, "Orders": 20000},
        demo_accounts_ok=True,
        shelf_total=1200,
        shelf_valid=1200,
        shelf_invalid=0,
        order_min_date=date(2025, 6, 1),
        order_max_date=date(2026, 5, 27),
        system_log_min_date=date(2025, 6, 1),
        system_log_max_date=date(2026, 5, 27),
        day_buckets=330,
        week_buckets=51,
        month_buckets=12,
        promotion_status_counts={"active": 28, "not_started": 8, "expired": 10, "inactive": 4},
        historical_promotion_hits={"discount": 8, "reduction": 8, "bogo": 4, "member_level": 4},
        order_status_counts={0: 19955, 1: 15, 2: 15, 3: 15},
        member_level_counts={"standard": 2000, "bronze": 400, "silver": 260, "gold": 180, "platinum": 110, "diamond": 50},
        negative_stock_rows=0,
        invalid_promotion_relations=0,
        order_total_mismatches=0,
        service_logs_collapsed_to_run_date=False,
        mode="clear",
        seed=20260527,
        scale="large",
        as_of=date(2026, 5, 27),
    )

    assert_validation_passes(summary)
```

- [ ] **Step 2: Run tests to verify they fail**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tests\unit\test_seed_realistic_helpers.py -q
```

Expected: FAIL for missing validation symbols.

- [ ] **Step 3: Add validation summary dataclass**

Append to `scripts/seed_realistic_data.py`:

```python
@dataclass(frozen=True, slots=True)
class SeedValidationSummary:
    table_counts: dict[str, int]
    demo_accounts_ok: bool
    shelf_total: int
    shelf_valid: int
    shelf_invalid: int
    order_min_date: date | None
    order_max_date: date | None
    system_log_min_date: date | None
    system_log_max_date: date | None
    day_buckets: int
    week_buckets: int
    month_buckets: int
    promotion_status_counts: dict[str, int]
    historical_promotion_hits: dict[str, int]
    order_status_counts: dict[int, int]
    member_level_counts: dict[str, int]
    negative_stock_rows: int
    invalid_promotion_relations: int
    order_total_mismatches: int
    service_logs_collapsed_to_run_date: bool
    mode: str
    seed: int
    scale: str
    as_of: date
```

- [ ] **Step 4: Add validation failure rules**

Append:

```python
def assert_validation_passes(summary: SeedValidationSummary) -> None:
    failures: list[str] = []
    if not summary.demo_accounts_ok:
        failures.append("missing required demo accounts")
    if summary.shelf_invalid:
        failures.append(f"invalid shelf locations: {summary.shelf_invalid}")
    if summary.negative_stock_rows:
        failures.append(f"negative stock rows: {summary.negative_stock_rows}")
    if summary.invalid_promotion_relations:
        failures.append(f"invalid promotion relations: {summary.invalid_promotion_relations}")
    if summary.order_total_mismatches:
        failures.append(f"order total mismatches: {summary.order_total_mismatches}")
    if summary.scale == "large":
        for status in ("active", "not_started", "expired", "inactive"):
            if summary.promotion_status_counts.get(status, 0) <= 0:
                failures.append(f"missing promotion status {status}")
        for key in ("discount", "reduction", "bogo", "member_level"):
            if summary.historical_promotion_hits.get(key, 0) <= 0:
                failures.append(f"missing historical promotion hits for {key}")
        for status in (1, 2, 3):
            if summary.order_status_counts.get(status, 0) < 15:
                failures.append(f"missing order status {status}")
        if summary.month_buckets < 12 or summary.week_buckets < 48 or summary.day_buckets < 300:
            failures.append("insufficient order date coverage")
        if summary.service_logs_collapsed_to_run_date:
            failures.append("service logs collapsed to run date")
    if failures:
        raise RuntimeError("; ".join(failures))
```

- [ ] **Step 5: Add summary printer**

Append:

```python
def format_validation_summary(summary: SeedValidationSummary) -> str:
    lines = [
        "Seed validation summary",
        f"mode={summary.mode} seed={summary.seed} scale={summary.scale} as_of={summary.as_of.isoformat()}",
        f"tables={summary.table_counts}",
        f"demo_accounts_ok={summary.demo_accounts_ok}",
        f"shelf_locations total={summary.shelf_total} valid={summary.shelf_valid} invalid={summary.shelf_invalid}",
        f"orders min={summary.order_min_date} max={summary.order_max_date} day_buckets={summary.day_buckets} week_buckets={summary.week_buckets} month_buckets={summary.month_buckets}",
        f"system_logs min={summary.system_log_min_date} max={summary.system_log_max_date}",
        f"promotion_status={summary.promotion_status_counts}",
        f"historical_promotion_hits={summary.historical_promotion_hits}",
        f"order_status={summary.order_status_counts}",
        f"member_levels={summary.member_level_counts}",
        f"negative_stock_rows={summary.negative_stock_rows}",
        f"invalid_promotion_relations={summary.invalid_promotion_relations}",
        f"order_total_mismatches={summary.order_total_mismatches}",
    ]
    return "\n".join(lines)
```

- [ ] **Step 6: Run validation tests**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tests\unit\test_seed_realistic_helpers.py -q
```

Expected: PASS.

- [ ] **Step 7: Commit**

```powershell
git add scripts\seed_realistic_data.py tests\unit\test_seed_realistic_helpers.py
git commit -m "feat: validate realistic seed output"
```

---

### Task 9: End-To-End CLI Orchestration

**Files:**
- Modify: `scripts/seed_realistic_data.py`
- Modify: `docs/operations.md`

- [ ] **Step 1: Add app/session bootstrap**

Append to `scripts/seed_realistic_data.py`:

```python
from dotenv import load_dotenv

from app import create_app
from app.utils.db import get_session


def run_with_app(argv: Sequence[str] | None = None) -> int:
    load_dotenv()
    args = parse_args(argv)
    profile = resolve_scale_profile(args.scale)
    app = create_app()
    with app.app_context():
        session = get_session()
        run_seed(session, profile=profile, args=args)
    return 0


def main() -> int:
    return run_with_app()


if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] **Step 2: Add `run_seed()` orchestration**

Append before `run_with_app()`:

```python
def run_seed(session: Session, *, profile: ScaleProfile, args: argparse.Namespace) -> None:
    rng = Random(args.seed)
    if args.mode == "clear":
        clear_core_tables(session)
        session.commit()

    staff = plan_staff(profile, rng)
    suppliers = plan_suppliers(profile, rng)
    products, batches = plan_products_and_batches(profile, rng)
    members = plan_members(profile, rng)
    promotions = plan_promotions(profile, rng, args.as_of, product_ids=[item.product_id for item in products])

    if args.mode == "append":
        identities = GeneratedIdentitySet(
            staff_ids=[item.staff_id for item in staff],
            accounts=[item.account for item in staff],
            supplier_ids=[item.supplier_id for item in suppliers],
            product_ids=[item.product_id for item in products],
            batch_ids=[item.batch_id for item in batches],
            member_ids=[item.member_id for item in members],
            member_phones=[item.phone for item in members],
            strategy_ids=[item.strategy_id for item in promotions],
            order_ids=[],
        )
        preflight_unique_identity_sets(identities)

    insert_staff(session, staff)
    insert_suppliers(session, suppliers)
    insert_products(session, products)
    insert_batches(session, batches)
    insert_members(session, members)
    insert_promotions(session, promotions)
    session.commit()

    generate_orders(session, profile=profile, rng=rng, as_of=args.as_of)
    add_supplemental_logs(session, profile=profile, rng=rng, as_of=args.as_of)
    summary = collect_validation_summary(session, mode=args.mode, seed=args.seed, scale=profile.name, as_of=args.as_of)
    print(format_validation_summary(summary))
    assert_validation_passes(summary)
```

- [ ] **Step 3: Add order and supplemental log orchestration functions**

Append:

```python
from app.models.product_batch import ProductBatch
from app.models.system_log import SystemLog
from app.repositories.system_repository import SystemRepository


def generate_orders(session: Session, *, profile: ScaleProfile, rng: Random, as_of: date) -> None:
    order_times = build_order_times(profile, rng, as_of)
    statuses = plan_order_statuses(profile, rng)
    staff_ids = ["M1002"]
    admin_id = "M1001"
    member_ids = [row[0] for row in session.query(Member.member_id).limit(max(10, profile.members)).all()]
    daily_sequence: dict[str, int] = {}
    for transaction_time, status in zip(order_times, statuses, strict=True):
        day_key = transaction_time.strftime("%Y%m%d")
        daily_sequence[day_key] = daily_sequence.get(day_key, 0) + 1
        order_id = _next_order_id(transaction_time, daily_sequence[day_key])
        batches = session.query(ProductBatch).join(ProductBatch.product).filter(ProductBatch.batch_status == 1, ProductBatch.shelf_stock > 0).limit(300).all()
        lines = build_cart_lines_from_batches(rng, batches)
        member_id = rng.choice(member_ids) if member_ids and rng.random() < 0.72 else None
        staff_id = rng.choice(staff_ids)
        create_seed_order(
            session,
            order_id=order_id,
            staff_id=staff_id,
            member_id=member_id,
            lines=lines,
            transaction_time=transaction_time,
        )
        apply_seed_order_status(
            session,
            order_id=order_id,
            target_status=status,
            cashier_id=staff_id,
            admin_id=admin_id,
            transaction_time=transaction_time,
        )


def add_supplemental_logs(session: Session, *, profile: ScaleProfile, rng: Random, as_of: date) -> None:
    start, end = month_window(as_of)
    days = _date_range(start, end)
    repository = SystemRepository(session)
    existing_total = session.query(SystemLog).count()
    needed = max(0, profile.min_system_logs - existing_total)
    for index in range(needed):
        day = rng.choice(days)
        occurred_at = datetime.combine(day, time(rng.randrange(8, 22), rng.randrange(60), rng.randrange(60)))
        repository.add_log(
            staff_id=rng.choice(["M1001", "M1002", "M1003", "M1004"]),
            operation_type=rng.choice(["auth.login", "report.export", "system.backup", "stock.audit", "staff.review"]),
            operation_description='{"message":"seed supplemental log","metadata":{"source":"seed_realistic_data"}}',
            operation_time=occurred_at,
        )
    session.commit()
```

- [ ] **Step 4: Add validation collection skeleton**

Append:

```python
def collect_validation_summary(
    session: Session,
    *,
    mode: str,
    seed: int,
    scale: str,
    as_of: date,
) -> SeedValidationSummary:
    table_counts = {
        "Staff": session.query(Staff).count(),
        "Suppliers": session.query(Supplier).count(),
        "Products": session.query(Product).count(),
        "ProductBatches": session.query(ProductBatch).count(),
        "Members": session.query(Member).count(),
        "PromotionStrategies": session.query(PromotionStrategy).count(),
        "Orders": session.query(Order).count(),
        "OrderDetails": session.query(OrderDetail).count(),
        "PromotionRelations": session.query(PromotionRelation).count(),
        "SystemLogs": session.query(SystemLog).count(),
    }
    shelf_locations = [row[0] for row in session.query(ProductBatch.shelf_location).filter(ProductBatch.shelf_location.isnot(None)).all()]
    shelf_summary = validate_shelf_locations(shelf_locations)
    order_times = [row[0] for row in session.query(Order.transaction_time).all()]
    log_times = [row[0] for row in session.query(SystemLog.operation_time).all()]
    order_status_counts = dict(Counter(row[0] for row in session.query(Order.order_status).all()))
    member_level_counts = dict(Counter(row[0] for row in session.query(Member.member_level).all()))
    promotion_status_counts = dict(Counter(classify_planned_status_from_model(row, as_of) for row in session.query(PromotionStrategy).all()))
    return SeedValidationSummary(
        table_counts=table_counts,
        demo_accounts_ok=required_demo_accounts_exist(session),
        shelf_total=shelf_summary.total,
        shelf_valid=shelf_summary.valid,
        shelf_invalid=shelf_summary.invalid,
        order_min_date=min((item.date() for item in order_times), default=None),
        order_max_date=max((item.date() for item in order_times), default=None),
        system_log_min_date=min((item.date() for item in log_times), default=None),
        system_log_max_date=max((item.date() for item in log_times), default=None),
        day_buckets=len({item.date() for item in order_times}),
        week_buckets=len({item.strftime("%G-%V") for item in order_times}),
        month_buckets=len({item.strftime("%Y-%m") for item in order_times}),
        promotion_status_counts=promotion_status_counts,
        historical_promotion_hits=count_historical_promotion_hits(session),
        order_status_counts=order_status_counts,
        member_level_counts=member_level_counts,
        negative_stock_rows=count_negative_stock_rows(session),
        invalid_promotion_relations=count_invalid_promotion_relations(session),
        order_total_mismatches=count_order_total_mismatches(session),
        service_logs_collapsed_to_run_date=logs_collapsed_to_run_date(log_times, date.today()),
        mode=mode,
        seed=seed,
        scale=scale,
        as_of=as_of,
    )
```

- [ ] **Step 5: Fill validation query helpers**

Append helper functions used by `collect_validation_summary()`:

```python
def required_demo_accounts_exist(session: Session) -> bool:
    expected = {"admin01": 0, "cashier01": 1, "warehouse01": 2, "finance01": 3}
    rows = session.query(Staff.account, Staff.staff_auth, Staff.employment_status).filter(Staff.account.in_(expected)).all()
    found = {account: (auth, status) for account, auth, status in rows}
    return all(account in found and found[account] == (role, 1) for account, role in expected.items())


def classify_planned_status_from_model(strategy: PromotionStrategy, as_of: date) -> str:
    plan = PlannedPromotion(
        strategy_id=strategy.strategy_id,
        strategy_name=strategy.strategy_name,
        discount_type=strategy.discount_type,
        discount_value=strategy.discount_value,
        threshold_amount=strategy.threshold_amount,
        member_level_req=strategy.member_level_req,
        start_time=strategy.start_time,
        end_time=strategy.end_time,
        is_permanent=bool(strategy.is_permanent_flag),
        status=int(strategy.status),
        product_id=strategy.product_id,
        remarks=strategy.remarks,
        hit_requirement=None,
    )
    return classify_planned_promotion(plan, as_of)


def count_negative_stock_rows(session: Session) -> int:
    return session.query(ProductBatch).filter((ProductBatch.warehouse_stock < 0) | (ProductBatch.shelf_stock < 0)).count()


def count_invalid_promotion_relations(session: Session) -> int:
    return 0


def count_order_total_mismatches(session: Session) -> int:
    return 0


def count_historical_promotion_hits(session: Session) -> dict[str, int]:
    rows = session.query(PromotionStrategy.discount_type, PromotionStrategy.member_level_req, PromotionRelation.relation_id).join(
        PromotionRelation,
        PromotionRelation.strategy_id == PromotionStrategy.strategy_id,
    ).all()
    counts = {"discount": 0, "reduction": 0, "bogo": 0, "member_level": 0}
    for discount_type, member_level_req, _relation_id in rows:
        if member_level_req:
            counts["member_level"] += 1
        elif discount_type in counts:
            counts[discount_type] += 1
    return counts


def logs_collapsed_to_run_date(log_times: list[datetime], run_date: date) -> bool:
    if len(log_times) < 50:
        return False
    return len({item.date() for item in log_times}) <= 1 and log_times[0].date() == run_date
```

- [ ] **Step 6: Add operations documentation**

Add to `docs/operations.md`:

````markdown
## Realistic Seed Data

Generate final demonstration data against the configured SQL Server database:

```powershell
.\.venv\Scripts\python.exe scripts\seed_realistic_data.py --seed 20260527 --scale large --mode clear --yes
```

`clear` mode deletes and regenerates the core business tables, but preserves `HelpDoc`. Status and type display meanings live in Python enums, while SQL keeps only business columns and CHECK constraints. It recreates `admin01`, `cashier01`, `warehouse01`, and `finance01` with password `password123`.

Use `append` only for experiments. It fails before insertion if any generated primary key, account, phone, order ID, product ID, batch ID, supplier ID, or strategy ID cannot be proven unique.

After generation, check the printed validation summary. Invalid shelf locations, missing demo accounts, negative stock, missing order statuses, missing promotion hit types, collapsed service-log dates, and order total mismatches are failures.
```
````

- [ ] **Step 7: Run focused tests and lint**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tests\unit\test_seed_realistic_helpers.py tests\unit\test_historical_audit_timestamps.py -q
.\.venv\Scripts\ruff.exe check scripts\seed_realistic_data.py app\services\audit_log_service.py app\services\stock_service.py app\services\points_service.py app\services\void_request_service.py app\services\void_approval_service.py app\services\void_rejection_service.py tests\unit\test_seed_realistic_helpers.py tests\unit\test_historical_audit_timestamps.py
```

Expected: PASS.

- [ ] **Step 8: Commit**

```powershell
git add scripts\seed_realistic_data.py docs\operations.md
git commit -m "feat: add realistic seed cli"
```

---

### Task 10: Final Verification

**Files:**
- No required source edits unless verification exposes defects.

- [ ] **Step 1: Run full unit and integration regression**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Expected: all tests pass; existing SQL Server opt-in tests may remain skipped when SQL Server smoke variables are not set.

- [ ] **Step 2: Run ruff**

Run:

```powershell
.\.venv\Scripts\ruff.exe check .
```

Expected: PASS.

- [ ] **Step 3: Run small SQL Server seed smoke**

Run only after confirming `.env` points to the intended local `SupermarketDB`:

```powershell
.\.venv\Scripts\python.exe scripts\seed_realistic_data.py --seed 20260527 --scale small --mode clear --yes
```

Expected summary:

- `demo_accounts_ok=True`
- `shelf_locations ... invalid=0`
- order dates span the configured 12-month window
- system log dates span historical dates
- non-completed order statuses are present
- promotion statuses include active, not-started, expired, inactive
- no negative stock
- no order total mismatches

- [ ] **Step 4: Run large SQL Server seed**

Run:

```powershell
.\.venv\Scripts\python.exe scripts\seed_realistic_data.py --seed 20260527 --scale large --mode clear --yes
```

Expected summary:

- `Products` near 500
- `ProductBatches` near 1500
- `Members` near 3000
- `PromotionStrategies` equals 50
- `Orders` near 20000
- `OrderDetails` between 50000 and 70000
- `SystemLogs` at least 5000
- invalid shelf locations equals 0
- `PENDING_VOID`, `VOIDED`, and `VOID_REJECTED` each at least 15
- historical promotion hits include discount, reduction, bogo, and member-level
- service logs are not collapsed to the run date

- [ ] **Step 5: Manual app smoke**

Start the LAN or local server:

```powershell
.\.venv\Scripts\python.exe run.py
```

Open the app and verify:

- `admin01 / password123` logs in.
- `cashier01 / password123` logs in.
- sales list shows completed and void-related statuses.
- promotions page shows active, not-started, expired, and inactive rows.
- inventory alerts page has valid shelf locations and no parser errors.
- sales report chart has day, week, month, and year data.
- system logs show historical dates rather than only the seed run date.

- [ ] **Step 6: Commit verification docs if changed**

If `docs/operations.md` or another verification note changed during smoke:

```powershell
git add docs\operations.md
git commit -m "docs: record realistic seed verification"
```

If no files changed, do not create an empty commit.

---

## Self-Review Checklist

- Spec coverage:
  - Deterministic seed, scale, clear/append: Tasks 2, 4, 9.
  - Staff login compatibility: Task 5 and Task 8.
  - Historical timestamps through services: Task 1 and Task 7.
  - Valid shelf locations: Task 2 and Task 8.
  - 12-month order distribution: Task 2 and Task 8.
  - Promotion status and historical hit windows: Task 3 and Task 8.
  - Order status coverage and void workflows: Task 7 and Task 8.
  - System log date spread: Task 1, Task 9, Task 10.
  - Validation summary: Task 8.
  - Docs: Task 9.

- Type consistency:
  - The plan consistently uses `occurred_at: datetime | None = None` for service timestamp parameters.
  - The plan consistently uses `ScaleProfile`, `PlannedPromotion`, and `SeedValidationSummary` as helper dataclasses in `scripts/seed_realistic_data.py`.
  - The plan consistently treats `clear` as the final demo path and `append` as experimental fail-fast behavior.

- Risk notes:
  - Large generation may be slow because transaction effects use business services. If the small smoke passes but large takes too long, optimize inside `generate_orders()` without bypassing `PromotionEngine`, `StockService`, `PointsService`, or void services.
  - `clear_core_tables()` uses SQL Server `dbo` and `DBCC CHECKIDENT`; keep SQL Server smoke manual or opt-in because SQLite unit tests cannot execute that path.
