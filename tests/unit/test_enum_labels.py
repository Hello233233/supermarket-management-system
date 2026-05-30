from __future__ import annotations

from app.models.enums import (
    BusinessStatus,
    EmploymentStatus,
    ProductStatus,
    PromotionType,
    RecordStatus,
)


def test_status_and_type_enums_provide_display_labels() -> None:
    assert EmploymentStatus.INACTIVE.label == "离职"
    assert EmploymentStatus.ACTIVE.label == "在职"
    assert BusinessStatus.ACTIVE.label == "启用"
    assert BusinessStatus.DISABLED.label == "停用"
    assert ProductStatus.ACTIVE.label == "启用"
    assert ProductStatus.INACTIVE.label == "停用"
    assert RecordStatus.ACTIVE.label == "启用"
    assert RecordStatus.INACTIVE.label == "停用"
    assert PromotionType.DISCOUNT.label == "折扣"
    assert PromotionType.REDUCTION.label == "满减"
    assert PromotionType.BOGO.label == "买赠"
