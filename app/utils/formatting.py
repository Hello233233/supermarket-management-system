"""Shared datetime formatting helpers.

All user-visible datetime output must use helpers from this module;
raw datetime.isoformat() is never acceptable for display.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta


def truncate_to_seconds(dt: datetime) -> datetime:
    """Return a copy with microseconds set to zero."""
    return dt.replace(microsecond=0)


def format_display(dt: datetime | None) -> str:
    """Format to seconds precision for business-visible output."""
    if dt is None:
        return ""
    return dt.replace(microsecond=0).isoformat()


def format_date_display(value: date | None) -> str:
    """Format date-only business fields consistently."""
    if value is None:
        return ""
    return value.isoformat()


def format_filter_datetime(value: datetime | None, *, is_end: bool) -> str | None:
    """Format a parsed datetime filter for query strings and form echo values."""
    if value is None:
        return None

    clean = value.replace(microsecond=0)
    if is_end and clean.time() == time.min:
        return (clean - timedelta(days=1)).date().isoformat()
    if clean.time() == time.min:
        return clean.date().isoformat()
    return clean.isoformat()


def format_audit_display(dt: datetime) -> str:
    """Format to 2-decimal-seconds precision for audit/log page display."""
    micros = dt.microsecond
    base = dt.replace(microsecond=0).isoformat()
    return f"{base}.{micros // 10000:02d}"


def format_audit_export(dt: datetime) -> str:
    """Format to 5-decimal-seconds precision for audit/log export."""
    micros = dt.microsecond
    base = dt.replace(microsecond=0).isoformat()
    return f"{base}.{micros // 10:05d}"


def date_to_exclusive_upper(end_date: date) -> datetime:
    """Convert an end-date to the exclusive upper bound for half-open interval.

    Returns the next day at 00:00:00 so callers can use ``< bound`` to
    match all instants strictly before midnight of the following day.
    """
    return datetime.combine(end_date + timedelta(days=1), time.min)
