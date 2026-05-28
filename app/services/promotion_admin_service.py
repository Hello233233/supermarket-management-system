"""Promotion administration workflows."""

from __future__ import annotations

import calendar
import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime, time
from decimal import Decimal
from math import ceil

from sqlalchemy.orm import Session

from app.models.enums import PromotionType, RecordStatus
from app.models.promotion import PromotionStrategy
from app.repositories.product_repository import ProductRepository
from app.repositories.promotion_repository import PromotionRepository
from app.services.member_level_service import MemberLevelService
from app.services.unit_of_work import UnitOfWork
from app.utils.errors import ConflictError, NotFoundError, ValidationError
from app.utils.formatting import truncate_to_seconds


@dataclass(slots=True)
class PromotionListFilters:
    query: str = ""
    status: str = "all"
    start_date: date | None = None
    end_date: date | None = None
    permanent: str | None = None
    page: int = 1
    page_size: int = 20


@dataclass(slots=True)
class PromotionListResult:
    filters: PromotionListFilters
    items: list[PromotionStrategy]
    total: int

    @property
    def total_pages(self) -> int:
        return max(1, ceil(self.total / self.filters.page_size)) if self.total else 1

    @property
    def has_previous(self) -> bool:
        return self.filters.page > 1

    @property
    def has_next(self) -> bool:
        return self.filters.page < self.total_pages


class PromotionAdminService:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.promotions = PromotionRepository(session)
        self.products = ProductRepository(session)

    def list_strategies(
        self,
        query: str | None = None,
        status: str | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
        permanent: str | None = None,
    ) -> list[PromotionStrategy]:
        keywords = tuple(self._split_keywords(query or ""))
        resolved_status = self._resolve_status(status)
        has_filters = (
            keywords
            or resolved_status is not None
            or start_date is not None
            or end_date is not None
            or permanent is not None
        )
        if not has_filters:
            return self.promotions.list_all()
        return self.promotions.list_filtered(
            keywords=keywords,
            status=resolved_status,
            start_date=start_date,
            end_date=end_date,
            permanent=permanent,
        )

    def list_strategy_page(
        self,
        *,
        query: str | None = None,
        status: str | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
        permanent: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> PromotionListResult:
        filters = PromotionListFilters(
            query=query or "",
            status=status or "all",
            start_date=start_date,
            end_date=end_date,
            permanent=permanent,
            page=page,
            page_size=page_size,
        )
        keywords = tuple(self._split_keywords(filters.query))
        resolved_status = self._resolve_status(filters.status)
        items, total = self.promotions.list_filtered_paginated(
            keywords=keywords,
            status=resolved_status,
            start_date=filters.start_date,
            end_date=filters.end_date,
            permanent=filters.permanent,
            page=filters.page,
            page_size=filters.page_size,
        )
        if total and filters.page > max(1, ceil(total / filters.page_size)):
            filters.page = max(1, ceil(total / filters.page_size))
            items, total = self.promotions.list_filtered_paginated(
                keywords=keywords,
                status=resolved_status,
                start_date=filters.start_date,
                end_date=filters.end_date,
                permanent=filters.permanent,
                page=filters.page,
                page_size=filters.page_size,
            )
        return PromotionListResult(filters=filters, items=items, total=total)

    def create_strategy(self, payload: Mapping[str, object], *, actor_id: str) -> PromotionStrategy:
        strategy_id = str(payload.get("strategy_id") or payload.get("strategyId") or "").strip()
        if not strategy_id:
            raise ValidationError("策略编号不能为空。")
        if self.promotions.get_by_id(strategy_id) is not None:
            raise ConflictError(f"促销策略 {strategy_id} 已存在。")

        strategy = PromotionStrategy(strategy_id=strategy_id)
        self._apply_payload(strategy, payload, require_full_payload=True)

        with UnitOfWork.from_session(self.session) as uow:
            uow.promotions.add_strategy(strategy)
            uow.audit_logs.record(
                actor_id=actor_id,
                operation_type="promotion.create",
                message=f"已创建促销策略 {strategy.strategy_id}",
                metadata={
                    "strategy_id": strategy.strategy_id,
                    "discount_type": strategy.discount_type,
                    "product_id": strategy.product_id,
                    "status": strategy.status,
                },
            )
        return strategy

    def update_strategy(
        self,
        strategy_id: str,
        payload: Mapping[str, object],
        *,
        actor_id: str,
    ) -> PromotionStrategy:
        with UnitOfWork.from_session(self.session) as uow:
            strategy = uow.promotions.get_by_id(strategy_id)
            if strategy is None:
                raise NotFoundError(f"未找到促销策略 {strategy_id}。")
            self._apply_payload(strategy, payload, require_full_payload=False)
            uow.audit_logs.record(
                actor_id=actor_id,
                operation_type="promotion.update",
                message=f"已更新促销策略 {strategy.strategy_id}",
                metadata={
                    "strategy_id": strategy.strategy_id,
                    "discount_type": strategy.discount_type,
                    "product_id": strategy.product_id,
                    "status": strategy.status,
                },
            )
        return strategy

    def _apply_payload(
        self,
        strategy: PromotionStrategy,
        payload: Mapping[str, object],
        *,
        require_full_payload: bool,
    ) -> None:
        if require_full_payload or "strategy_name" in payload or "strategyName" in payload:
            strategy.strategy_name = self._text(
                payload.get("strategy_name") or payload.get("strategyName"),
                field_name="策略名称",
            )

        if require_full_payload or "discount_type" in payload or "discountType" in payload:
            raw_discount_type = self._text(
                payload.get("discount_type") or payload.get("discountType"),
                field_name="优惠类型",
            ).lower()
            try:
                strategy.discount_type = PromotionType(raw_discount_type).value
            except ValueError as exc:
                raise ValidationError("优惠类型不正确。") from exc

        if require_full_payload or "discount_value" in payload or "discountValue" in payload:
            strategy.discount_value = self._optional_decimal(
                payload.get("discount_value") or payload.get("discountValue")
            )
        if require_full_payload or "threshold_amount" in payload or "thresholdAmount" in payload:
            strategy.threshold_amount = self._optional_decimal(
                payload.get("threshold_amount") or payload.get("thresholdAmount")
            )
        if require_full_payload or "member_level_req" in payload or "memberLevelReq" in payload:
            raw_member_level = (
                payload.get("member_level_req")
                if "member_level_req" in payload
                else payload.get("memberLevelReq")
            )
            strategy.member_level_req = MemberLevelService.validate_optional_level_key(
                raw_member_level
            )
        if require_full_payload or "remarks" in payload:
            strategy.remarks = str(payload.get("remarks") or "").strip() or None
        if require_full_payload or "product_id" in payload or "productId" in payload:
            product_id = (
                str(payload.get("product_id") or payload.get("productId") or "").strip() or None
            )
            if product_id is not None and self.products.get_by_id(product_id) is None:
                raise NotFoundError(f"未找到商品 {product_id}。")
            strategy.product_id = product_id
        if require_full_payload or "start_time" in payload or "startTime" in payload:
            strategy.start_time = self._datetime(
                payload.get("start_time") or payload.get("startTime"),
                field_name="开始时间",
                is_end=False,
            )
        if require_full_payload or "end_time" in payload or "endTime" in payload:
            strategy.end_time = self._datetime(
                payload.get("end_time") if "end_time" in payload else payload.get("endTime"),
                field_name="结束时间",
                is_end=True,
            )
        if require_full_payload or "status" in payload:
            strategy.status = self._status(payload.get("status", RecordStatus.ACTIVE.value))

        discount_value_changed = (
            require_full_payload or "discount_value" in payload or "discountValue" in payload
        )

        # T153: BOGO normalization applies to create and partial update paths.
        if strategy.discount_type == PromotionType.BOGO.value:
            if strategy.threshold_amount is None:
                strategy.threshold_amount = Decimal("0")
            strategy.discount_value = None

        # T156: Discount percentage conversion — only when discount_value is being set
        if (
            discount_value_changed
            and strategy.discount_type == PromotionType.DISCOUNT.value
            and strategy.discount_value is not None
        ):
            dv = strategy.discount_value
            if 0 < dv < 1:
                raise ValidationError("请输入1-100的优惠百分比，而非小数。")
            if 1 <= dv <= 100:
                strategy.discount_value = dv / Decimal("100")
            elif dv > 100:
                raise ValidationError("折扣百分比必须在1-100之间。")
            # dv <= 0 is left to _validate for unified messaging

        self._apply_permanent(strategy, payload)

        self._validate(strategy)

    @staticmethod
    def _apply_permanent(strategy: PromotionStrategy, payload: Mapping[str, object]) -> None:
        permanent_raw = payload.get("permanent")
        if permanent_raw is None:
            permanent_raw = payload.get("permanent_effect")
        if permanent_raw is None:
            return
        val = str(permanent_raw).strip()
        if val in ("1", "true", "True", "on"):
            strategy.is_permanent_flag = True
            strategy.end_time = None
        elif val in ("0", "false", "False"):
            strategy.is_permanent_flag = False

    @staticmethod
    def _validate(strategy: PromotionStrategy) -> None:
        if not strategy.strategy_name:
            raise ValidationError("策略名称不能为空。")
        if not strategy.is_permanent_flag and strategy.end_time is None:
            raise ValidationError("非永久生效促销必须填写结束时间。")
        if strategy.end_time is not None and strategy.start_time > strategy.end_time:
            raise ValidationError("开始时间必须早于结束时间。")
        today = date.today()
        try:
            max_start = date(today.year + 1, today.month, today.day)
        except ValueError:
            last_day = calendar.monthrange(today.year + 1, today.month)[1]
            max_start = date(today.year + 1, today.month, last_day)
        if strategy.start_time.date() > max_start:
            raise ValidationError("开始时间不能超过一年后。")

        # T153: BOGO must specify a product (independent of generic threshold check,
        # because BOGO threshold_amount is normalized to 0 in _apply_payload)
        if strategy.discount_type == PromotionType.BOGO.value and strategy.product_id is None:
            raise ValidationError("买赠促销必须指定商品。")

        # T154: REDUCTION must have threshold_amount (must precede generic check
        # so the more specific message takes priority)
        if strategy.discount_type == PromotionType.REDUCTION.value:
            if strategy.threshold_amount is None:
                raise ValidationError("满减促销必须填写门槛金额。")
            if strategy.threshold_amount <= 0:
                raise ValidationError("门槛金额必须大于 0。")

        # T155: DISCOUNT full-field (no product, no member level) requires threshold
        # (must precede generic check for specific error message)
        if strategy.discount_type == PromotionType.DISCOUNT.value:
            if strategy.product_id is None and strategy.member_level_req is None:
                if strategy.threshold_amount in (None, Decimal("0")):
                    raise ValidationError("普通全场折扣必须填写门槛金额。")

        if (
            strategy.product_id is None
            and strategy.member_level_req is None
            and strategy.threshold_amount is None
        ):
            raise ValidationError("促销策略必须至少指定商品、会员等级或整单门槛中的一种。")
        if strategy.member_level_req and not MemberLevelService.is_defined_level(
            strategy.member_level_req
        ):
            raise ValidationError(f"会员等级 {strategy.member_level_req} 未定义。")
        if strategy.discount_type in {
            PromotionType.DISCOUNT.value,
            PromotionType.REDUCTION.value,
        } and strategy.discount_value in (None, Decimal("0")):
            raise ValidationError("当前优惠类型必须填写优惠值。")
        if (
            strategy.discount_type == PromotionType.DISCOUNT.value
            and strategy.discount_value is not None
            and (strategy.discount_value <= 0 or strategy.discount_value > 1)
        ):
            raise ValidationError("折扣值必须在 0 到 1 之间。")
        if (
            strategy.discount_type == PromotionType.REDUCTION.value
            and strategy.discount_value is not None
            and strategy.discount_value <= 0
        ):
            raise ValidationError("优惠值必须大于 0。")

        # Threshold amount must be > 0 for non-BOGO types with a value set.
        # REDUCTION and DISCOUNT full-field are already handled above;
        # this catches DISCOUNT with product/member set but threshold <= 0.
        if (
            strategy.threshold_amount is not None
            and strategy.threshold_amount <= 0
            and strategy.discount_type != PromotionType.BOGO.value
        ):
            raise ValidationError("门槛金额必须大于 0。")

    @staticmethod
    def _text(raw: object, *, field_name: str) -> str:
        value = str(raw or "").strip()
        if not value:
            raise ValidationError(f"{field_name}不能为空。")
        return value

    @staticmethod
    def _optional_decimal(raw: object) -> Decimal | None:
        if raw in (None, ""):
            return None
        try:
            value = Decimal(str(raw))
        except Exception as exc:  # pragma: no cover
            raise ValidationError("数字字段格式不正确。") from exc
        if not value.is_finite():
            raise ValidationError("数字字段格式不正确。")
        return value

    @staticmethod
    def _datetime(raw: object, *, field_name: str, is_end: bool) -> datetime | None:
        if raw in (None, ""):
            if is_end:
                return None
            raise ValidationError(f"{field_name}不能为空。")
        text = str(raw).strip()
        try:
            if "T" in text or " " in text:
                return truncate_to_seconds(datetime.fromisoformat(text))
            parsed_date = date.fromisoformat(PromotionAdminService._normalize_date_text(text))
        except ValueError as exc:
            raise ValidationError(f"{field_name}格式不正确。") from exc
        return datetime.combine(parsed_date, time(23, 59, 59) if is_end else time.min)

    @staticmethod
    def _status(raw: object) -> int:
        try:
            parsed = int(raw)
        except (TypeError, ValueError) as exc:
            raise ValidationError("促销状态不正确。") from exc
        if parsed not in {int(RecordStatus.INACTIVE), int(RecordStatus.ACTIVE)}:
            raise ValidationError("促销状态不正确。")
        return parsed

    @staticmethod
    def _normalize_date_text(text: str) -> str:
        normalized = re.sub(r"\s+", "", text)
        return (
            normalized.replace("年", "-")
            .replace("月", "-")
            .replace("日", "")
            .replace("/", "-")
            .replace(".", "-")
        )

    @staticmethod
    def _resolve_status(status: str | None) -> str | None:
        if status in ("all", "active", "inactive", "expired", "not_started"):
            return status
        return None

    @staticmethod
    def derive_business_status(strategy: PromotionStrategy, *, now: datetime | None = None) -> str:
        current_time = now or datetime.utcnow()
        if strategy.status != RecordStatus.ACTIVE:
            return "inactive"
        if current_time < strategy.start_time:
            return "not_started"
        if strategy.is_permanent_flag:
            return "permanent-active"
        if strategy.end_time is None:
            return "inactive"
        if current_time > strategy.end_time:
            return "expired"
        return "active"

    @staticmethod
    def _parse_date(raw: str | None) -> date | None:
        if not raw:
            return None
        text = raw.strip()
        try:
            normalized = PromotionAdminService._normalize_date_text(text)
            return date.fromisoformat(normalized)
        except (ValueError, TypeError):
            return None

    @staticmethod
    def _parse_positive_int(raw_value: object, *, default: int) -> int:
        if raw_value in (None, ""):
            return default
        try:
            parsed = int(raw_value)
        except (TypeError, ValueError) as exc:
            raise ValidationError("分页参数不正确。") from exc
        if parsed < 1:
            raise ValidationError("分页参数不正确。")
        return parsed

    @staticmethod
    def _split_keywords(query: str) -> list[str]:
        return [keyword for keyword in re.split(r"\s+", query.strip()) if keyword]

    def generate_next_strategy_id(self) -> str:
        existing = [s.strategy_id for s in self.promotions.list_all()]
        year = str(date.today().year)
        prefix = f"DIS{year}-"
        max_seq = 0
        for sid in existing:
            if sid.startswith(prefix):
                try:
                    seq = int(sid[len(prefix):])
                    if seq > max_seq:
                        max_seq = seq
                except ValueError:
                    pass
        return f"{prefix}{max_seq + 1:02d}"
