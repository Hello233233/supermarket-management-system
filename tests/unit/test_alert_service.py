from __future__ import annotations

import json
from datetime import datetime, timedelta

from app.models import SystemLog
from app.models.enums import StaffRole
from app.services.alert_service import AlertService
from tests.conftest import seed_batch, seed_product_graph, seed_staff


def _login(client, *, account: str, password: str = "password123") -> None:
    response = client.post("/login", json={"account": account, "password": password})
    assert response.status_code == 200


def _shelf_remove_payload(batch_id: str, target_status: str) -> str:
    return json.dumps(
        {
            "message": f"下架 {batch_id}",
            "metadata": {
                "batch_id": batch_id,
                "target_status": target_status,
            },
        }
    )


def test_latest_shelf_remove_statuses_ignores_archived_historical_logs(
    db_session,
) -> None:
    seed_staff(
        db_session,
        staff_id="W245",
        account="warehouse245",
        role=StaffRole.WAREHOUSE.value,
    )
    seed_product_graph(db_session)
    seed_batch(db_session, batch_id="B-T245-ACTIVE", shelf_stock="0", expiry_offset_days=30)
    archived_batch = seed_batch(
        db_session,
        batch_id="B-T245-ARCHIVED",
        shelf_stock="0",
        expiry_offset_days=30,
    )
    archived_batch.batch_status = 0
    db_session.add_all(
        [
            SystemLog(
                staff_id="W245",
                operation_type="stock.shelf_remove",
                operation_description=_shelf_remove_payload(
                    "B-T245-ARCHIVED",
                    "held_unavailable",
                ),
                operation_time=datetime.utcnow() - timedelta(days=90),
            ),
            SystemLog(
                staff_id="W245",
                operation_type="stock.shelf_remove",
                operation_description=_shelf_remove_payload(
                    "B-T245-ACTIVE",
                    "held_unavailable",
                ),
                operation_time=datetime.utcnow(),
            ),
        ]
    )
    db_session.commit()

    statuses = AlertService(db_session)._latest_shelf_remove_statuses()

    assert statuses == {"B-T245-ACTIVE": "held_unavailable"}


def test_latest_shelf_remove_statuses_caps_log_scan(monkeypatch, db_session) -> None:
    captured: dict[str, object] = {}

    class RepositorySpy:
        def __init__(self, session) -> None:
            self.session = session

        def list_logs(self, **kwargs):
            captured.update(kwargs)
            return [], 0

    monkeypatch.setattr("app.services.alert_service.SystemRepository", RepositorySpy)

    statuses = AlertService(db_session)._latest_shelf_remove_statuses()

    assert statuses == {}
    assert captured["operation_type"] == "stock.shelf_remove"
    assert captured["page_size"] == AlertService.SHELF_REMOVE_LOG_SCAN_LIMIT


def test_alerts_exclude_archived_batches_and_detect_active_held_unavailable(
    client,
    db_session,
) -> None:
    seed_staff(
        db_session,
        staff_id="W245B",
        account="warehouse245b",
        role=StaffRole.WAREHOUSE.value,
    )
    seed_product_graph(db_session)
    seed_batch(db_session, batch_id="B-T245-HELD", shelf_stock="0", expiry_offset_days=30)
    archived_batch = seed_batch(
        db_session,
        batch_id="B-T245-ARCHIVED-HELD",
        shelf_stock="0",
        expiry_offset_days=30,
    )
    archived_batch.batch_status = 0
    db_session.add_all(
        [
            SystemLog(
                staff_id="W245B",
                operation_type="stock.shelf_remove",
                operation_description=_shelf_remove_payload(
                    "B-T245-HELD",
                    "held_unavailable",
                ),
                operation_time=datetime.utcnow(),
            ),
            SystemLog(
                staff_id="W245B",
                operation_type="stock.shelf_remove",
                operation_description=_shelf_remove_payload(
                    "B-T245-ARCHIVED-HELD",
                    "held_unavailable",
                ),
                operation_time=datetime.utcnow(),
            ),
        ]
    )
    db_session.commit()

    _login(client, account="warehouse245b")
    response = client.get("/alerts", headers={"Accept": "application/json"})
    payload = response.get_json()

    assert response.status_code == 200
    assert payload["alerts"]
    alert = payload["alerts"][0]
    assert "held_unavailable" in alert["categories"]
    assert "B-T245-ARCHIVED-HELD" not in json.dumps(payload, ensure_ascii=False)
