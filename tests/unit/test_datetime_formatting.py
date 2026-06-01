"""Unit tests for datetime formatting helpers."""

from datetime import date, datetime

from app.services.sales_query_service import SalesQueryService
from app.utils.formatting import (
    date_to_exclusive_upper,
    format_audit_display,
    format_audit_export,
    format_date_display,
    format_display,
    format_filter_datetime,
    truncate_to_seconds,
)

DT = datetime(2026, 5, 13, 8, 9, 10, 987654)
DT_ZERO_MICROS = datetime(2026, 5, 13, 8, 9, 10)


class TestTruncateToSeconds:
    def test_strips_microseconds(self):
        result = truncate_to_seconds(DT)
        assert result.microsecond == 0
        assert result == DT_ZERO_MICROS

    def test_preserves_other_fields(self):
        result = truncate_to_seconds(DT)
        assert result.year == 2026
        assert result.month == 5
        assert result.day == 13
        assert result.hour == 8
        assert result.minute == 9
        assert result.second == 10

    def test_does_not_mutate_input(self):
        original = DT
        truncate_to_seconds(original)
        assert original.microsecond == 987654


class TestFormatDisplay:
    def test_returns_seconds_precision_iso(self):
        result = format_display(DT)
        assert result == "2026-05-13T08:09:10"

    def test_handles_midnight(self):
        midnight = datetime(2026, 5, 13)
        result = format_display(midnight)
        assert result == "2026-05-13T00:00:00"

    def test_handles_end_of_day(self):
        clean = datetime(2026, 12, 31, 23, 59, 59)
        result = format_display(clean)
        assert result == "2026-12-31T23:59:59"

    def test_handles_none(self):
        assert format_display(None) == ""


class TestFormatAuditDisplay:
    def test_returns_2_decimal_places(self):
        result = format_audit_display(DT)
        assert result == "2026-05-13T08:09:10.98"

    def test_handles_zero_microseconds(self):
        result = format_audit_display(DT_ZERO_MICROS)
        assert result == "2026-05-13T08:09:10.00"

    def test_handles_full_precision(self):
        full = datetime(2026, 5, 13, 8, 9, 10, 999999)
        result = format_audit_display(full)
        assert result == "2026-05-13T08:09:10.99"


class TestFormatAuditExport:
    def test_returns_5_decimal_places(self):
        result = format_audit_export(DT)
        assert result == "2026-05-13T08:09:10.98765"

    def test_handles_zero_microseconds(self):
        result = format_audit_export(DT_ZERO_MICROS)
        assert result == "2026-05-13T08:09:10.00000"

    def test_matches_exact_5_digits(self):
        exact = datetime(2026, 5, 13, 8, 9, 10, 123450)
        result = format_audit_export(exact)
        assert result == "2026-05-13T08:09:10.12345"


class TestDateToExclusiveUpper:
    def test_returns_next_day_midnight(self):
        end_date = date(2026, 5, 13)
        result = date_to_exclusive_upper(end_date)
        assert result == datetime(2026, 5, 14)

    def test_handles_year_boundary(self):
        end_date = date(2026, 12, 31)
        result = date_to_exclusive_upper(end_date)
        assert result == datetime(2027, 1, 1)

    def test_handles_month_boundary(self):
        end_date = date(2026, 5, 31)
        result = date_to_exclusive_upper(end_date)
        assert result == datetime(2026, 6, 1)

    def test_has_no_microseconds(self):
        end_date = date(2026, 5, 13)
        result = date_to_exclusive_upper(end_date)
        assert result.microsecond == 0


class TestFormatFilterDatetime:
    def test_formats_start_midnight_as_date(self):
        result = format_filter_datetime(datetime(2026, 6, 1), is_end=False)
        assert result == "2026-06-01"

    def test_formats_end_exclusive_upper_as_user_selected_date(self):
        result = format_filter_datetime(datetime(2026, 6, 2), is_end=True)
        assert result == "2026-06-01"

    def test_preserves_non_midnight_datetime_filters(self):
        result = format_filter_datetime(datetime(2026, 6, 1, 15, 30, 45), is_end=True)
        assert result == "2026-06-01T15:30:45"

    def test_handles_none(self):
        assert format_filter_datetime(None, is_end=True) is None


class TestInventoryDateFilterFormatting:
    def test_formats_date_only_fields_consistently(self):
        assert format_date_display(date(2026, 5, 13)) == "2026-05-13"
        assert format_date_display(None) == ""

    def test_normalizes_inventory_date_filter_to_iso_date(self):
        result = SalesQueryService.parse_date_filter("2026/05/13", field_label="到期日期")
        assert result.isoformat() == "2026-05-13"
