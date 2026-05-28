from __future__ import annotations

from app.models.enums import BusinessStatus
from app.models.supplier import Supplier
from app.services.supplier_service import SupplierService


def test_supplier_search_supports_and_keywords_across_multiple_fields(db_session):
    db_session.add_all(
        [
            Supplier(
                supplier_id="G0001",
                company_name="Kangshifu Foods Shanghai",
                contact_person="LiSi",
                contact_phone="13976543210",
                business_status=BusinessStatus.ACTIVE.value,
                address="Shanghai",
            ),
            Supplier(
                supplier_id="G0002",
                company_name="Kangshifu Drinks Shanghai",
                contact_person="WangWu",
                contact_phone="13800000000",
                business_status=BusinessStatus.ACTIVE.value,
                address="Shanghai",
            ),
        ]
    )
    db_session.commit()

    result = SupplierService(db_session).list_suppliers({"q": "Kangshifu LiSi"})

    assert result.total == 1
    assert [supplier.supplier_id for supplier in result.items] == ["G0001"]
    assert result.filters.keywords == ("Kangshifu", "LiSi")


def test_supplier_search_can_filter_active_only(db_session):
    db_session.add_all(
        [
            Supplier(
                supplier_id="G0001",
                company_name="Kangshifu Foods Shanghai",
                contact_person="LiSi",
                contact_phone="13976543210",
                business_status=BusinessStatus.ACTIVE.value,
                address="Shanghai",
            ),
            Supplier(
                supplier_id="G0002",
                company_name="Kangshifu Drinks Shanghai",
                contact_person="LiSi",
                contact_phone="13900000002",
                business_status=BusinessStatus.DISABLED.value,
                address="Shanghai",
            ),
        ]
    )
    db_session.commit()

    result = SupplierService(db_session).list_suppliers({"q": "LiSi", "active_only": "1"})

    assert result.total == 1
    assert [supplier.supplier_id for supplier in result.items] == ["G0001"]
    assert result.filters.active_only is True
