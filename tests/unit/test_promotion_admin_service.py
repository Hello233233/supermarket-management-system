from __future__ import annotations

from datetime import datetime, timedelta
from decimal import Decimal

import pytest

from app.blueprints.promotions.routes import _serialize_strategy
from app.models.enums import RecordStatus
from app.models.promotion import PromotionStrategy
from app.services.promotion_admin_service import PromotionAdminService
from app.utils.errors import ValidationError
from app.utils.formatting import format_display


def _strategy(
    *,
    status: int = RecordStatus.ACTIVE.value,
    start_offset_days: int = -1,
    end_offset_days: int | None = 1,
    permanent: bool = False,
) -> PromotionStrategy:
    now = datetime.utcnow()
    return PromotionStrategy(
        strategy_id="PROMO-STATUS",
        strategy_name="Status",
        discount_type="discount",
        discount_value=Decimal("0.10"),
        threshold_amount=Decimal("100.00"),
        start_time=now + timedelta(days=start_offset_days),
        end_time=None if end_offset_days is None else now + timedelta(days=end_offset_days),
        is_permanent_flag=permanent,
        status=status,
    )


def test_format_display_returns_empty_string_for_none() -> None:
    assert format_display(None) == ""


@pytest.mark.parametrize(
    ("strategy", "expected"),
    [
        (_strategy(status=RecordStatus.INACTIVE.value), "inactive"),
        (_strategy(start_offset_days=1, end_offset_days=None, permanent=True), "not_started"),
        (_strategy(end_offset_days=None, permanent=True), "permanent-active"),
        (_strategy(start_offset_days=1, end_offset_days=3), "not_started"),
        (_strategy(start_offset_days=-3, end_offset_days=-1), "expired"),
        (_strategy(), "active"),
    ],
)
def test_derive_business_status_covers_phase22_statuses(strategy, expected) -> None:
    now = datetime.utcnow()
    assert PromotionAdminService.derive_business_status(strategy, now=now) == expected


def test_non_permanent_strategy_without_end_time_is_invalid(db_session) -> None:
    payload = {
        "strategy_id": "PROMO-NO-END",
        "strategy_name": "No End",
        "discount_type": "discount",
        "discount_value": "10",
        "threshold_amount": "100.00",
        "start_time": "2026-05-15",
        "status": "1",
        "permanent": "0",
    }

    with pytest.raises(ValidationError, match="非永久生效促销必须填写结束时间"):
        PromotionAdminService(db_session).create_strategy(payload, actor_id="A001")


def test_serialize_strategy_keeps_machine_end_time_null_for_permanent() -> None:
    strategy = _strategy(end_offset_days=None, permanent=True)

    payload = _serialize_strategy(strategy)

    assert payload["isPermanent"] is True
    assert payload["endTime"] is None
    assert payload["endTimeDisplay"] == "永久生效"
    assert payload["businessStatus"] == "permanent-active"
    assert payload["businessStatusLabel"] == "永久生效"
