from __future__ import annotations

import re
from datetime import date, timedelta

from app.models.enums import StaffRole
from tests.conftest import seed_staff


def _login(client, *, account: str, password: str = "password123") -> None:
    response = client.post("/login", json={"account": account, "password": password})
    assert response.status_code == 200


def _input_value(html: str, field_id: str) -> str:
    match = re.search(rf'id="{field_id}"[\s\S]*?value="([^"]*)"', html)
    assert match is not None, f"Missing input #{field_id}"
    return match.group(1)


def test_date_filter_pages_preserve_today_as_submitted(client, db_session) -> None:
    seed_staff(db_session, staff_id="A001", account="admin", role=StaffRole.ADMIN.value)
    _login(client, account="admin")

    today = date.today().isoformat()
    today_display = today.replace("-", "/")
    tomorrow_display = (date.today() + timedelta(days=1)).isoformat().replace("-", "/")
    cases = [
        ("/reports/sales", {"end": today_display}, "end"),
        ("/sales", {"end": today_display}, "end"),
        ("/system/logs", {"end": today_display}, "end"),
        ("/promotions", {"end": today_display}, "end"),
        ("/reports/inventory", {"expiring_before": today_display}, "expiring_before"),
    ]

    for path, query, field_id in cases:
        response = client.get(path, query_string=query)
        html = response.get_data(as_text=True)

        assert response.status_code == 200, path
        assert _input_value(html, field_id) == today_display
        assert tomorrow_display not in html
        assert "不能晚于今天" not in html


def test_sales_end_date_today_is_valid_and_tomorrow_is_rejected(client, db_session) -> None:
    seed_staff(db_session, staff_id="A001", account="admin", role=StaffRole.ADMIN.value)
    _login(client, account="admin")

    today = date.today().isoformat()
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    endpoints = ["/reports/sales", "/sales"]

    for path in endpoints:
        today_response = client.get(
            path,
            query_string={"end": today},
            headers={"Accept": "application/json"},
        )
        today_payload = today_response.get_json()

        assert today_response.status_code == 200, path
        assert today_payload["filters"]["end"] == today

        tomorrow_response = client.get(
            path,
            query_string={"end": tomorrow},
            headers={"Accept": "application/json"},
        )
        tomorrow_payload = tomorrow_response.get_json()

        assert tomorrow_response.status_code == 400, path
        assert "结束时间不能晚于今天" in tomorrow_payload["error"]
