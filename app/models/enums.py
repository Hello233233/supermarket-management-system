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
            StaffRole.ADMIN: "Administrator",
            StaffRole.CASHIER: "Cashier",
            StaffRole.WAREHOUSE: "Warehouse",
            StaffRole.FINANCE: "Finance",
        }[self]


class EmploymentStatus(IntEnum):
    INACTIVE = 0
    ACTIVE = 1


class BusinessStatus(IntEnum):
    ACTIVE = 0
    DISABLED = 1


class ProductStatus(IntEnum):
    ACTIVE = 0
    INACTIVE = 1


class OrderStatus(IntEnum):
    COMPLETED = 0
    PENDING_VOID = 1
    VOIDED = 2
    VOID_REJECTED = 3


class RecordStatus(IntEnum):
    INACTIVE = 0
    ACTIVE = 1


class PromotionType(StrEnum):
    DISCOUNT = "discount"
    REDUCTION = "reduction"
    BOGO = "bogo"
