"""Domain enums shared across the application."""

from __future__ import annotations

from enum import IntEnum, StrEnum


class StaffRole(IntEnum):
    ADMIN = 0
    CASHIER = 1
    WAREHOUSE = 2
    FINANCE = 3

    @property
    def label(self) -> str:
        return {
            StaffRole.ADMIN: "管理员",
            StaffRole.CASHIER: "收银员",
            StaffRole.WAREHOUSE: "仓库员",
            StaffRole.FINANCE: "财务",
        }[self]


class EmploymentStatus(IntEnum):
    INACTIVE = 0
    ACTIVE = 1

    @property
    def label(self) -> str:
        return {
            EmploymentStatus.INACTIVE: "离职",
            EmploymentStatus.ACTIVE: "在职",
        }[self]


class BusinessStatus(IntEnum):
    ACTIVE = 0
    DISABLED = 1

    @property
    def label(self) -> str:
        return {
            BusinessStatus.ACTIVE: "启用",
            BusinessStatus.DISABLED: "停用",
        }[self]


class ProductStatus(IntEnum):
    ACTIVE = 0
    INACTIVE = 1

    @property
    def label(self) -> str:
        return {
            ProductStatus.ACTIVE: "启用",
            ProductStatus.INACTIVE: "停用",
        }[self]


class OrderStatus(IntEnum):
    COMPLETED = 0
    PENDING_VOID = 1
    VOIDED = 2
    VOID_REJECTED = 3

    @property
    def key(self) -> str:
        return {
            OrderStatus.COMPLETED: "completed",
            OrderStatus.PENDING_VOID: "pending_void",
            OrderStatus.VOIDED: "voided",
            OrderStatus.VOID_REJECTED: "void_rejected",
        }[self]

    @property
    def label(self) -> str:
        return {
            OrderStatus.COMPLETED: "已完成",
            OrderStatus.PENDING_VOID: "待作废审批",
            OrderStatus.VOIDED: "已作废",
            OrderStatus.VOID_REJECTED: "审批驳回",
        }[self]


class RecordStatus(IntEnum):
    INACTIVE = 0
    ACTIVE = 1

    @property
    def label(self) -> str:
        return {
            RecordStatus.INACTIVE: "停用",
            RecordStatus.ACTIVE: "启用",
        }[self]


class PromotionType(StrEnum):
    DISCOUNT = "discount"
    REDUCTION = "reduction"
    BOGO = "bogo"

    @property
    def label(self) -> str:
        return {
            PromotionType.DISCOUNT: "折扣",
            PromotionType.REDUCTION: "满减",
            PromotionType.BOGO: "买赠",
        }[self]
