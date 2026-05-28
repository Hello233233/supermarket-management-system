from __future__ import annotations

import json

from app.models import SystemLog
from app.models.enums import EmploymentStatus, StaffRole
from app.services.staff_service import StaffService
from app.services.system_service import SystemService
from tests.conftest import seed_staff


def test_update_staff_audit_logs_sensitive_field_changes_without_password_secret(
    db_session,
) -> None:
    seed_staff(db_session, staff_id="A001", account="admin", role=StaffRole.ADMIN.value)
    staff = seed_staff(
        db_session,
        staff_id="C001",
        account="cashier",
        role=StaffRole.CASHIER.value,
        phone="13900000001",
    )
    original_password_hash = staff.password

    StaffService(db_session).update_staff(
        "C001",
        {
            "role": StaffRole.FINANCE.value,
            "employment_status": EmploymentStatus.INACTIVE.value,
            "staff_phone": "13900000002",
            "password": "new-password123",
        },
        actor_id="A001",
    )

    log = (
        db_session.query(SystemLog)
        .filter(SystemLog.operation_type == "staff.update")
        .order_by(SystemLog.operation_time.desc())
        .first()
    )
    assert log is not None
    payload = SystemService._parse_log(log.operation_description)
    metadata = payload["metadata"]

    assert metadata["staff_id"] == "C001"
    assert metadata["changes"]["role"] == {
        "before": int(StaffRole.CASHIER),
        "after": int(StaffRole.FINANCE),
    }
    assert metadata["changes"]["employment_status"] == {
        "before": int(EmploymentStatus.ACTIVE),
        "after": int(EmploymentStatus.INACTIVE),
    }
    assert metadata["changes"]["staff_phone"] == {
        "before": "13900000001",
        "after": "13900000002",
    }
    assert metadata["changes"]["password"] == {"changed": True}

    serialized_log = json.dumps(payload, ensure_ascii=False)
    assert "new-password123" not in serialized_log
    assert original_password_hash not in serialized_log
