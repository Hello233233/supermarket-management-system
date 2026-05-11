from decimal import Decimal

import pytest

from app.services.common import format_quantity


class TestFormatQuantity:
    def test_positive_integer_decimal_returns_plain_integer_string(self):
        assert format_quantity(Decimal("5.000")) == "5"

    def test_zero_returns_zero_string(self):
        assert format_quantity(Decimal("0.000")) == "0"

    def test_plain_integer_decimal(self):
        assert format_quantity(Decimal("123")) == "123"

    def test_large_integer(self):
        assert format_quantity(Decimal("999999.000")) == "999999"

    def test_int_input(self):
        assert format_quantity(42) == "42"

    def test_float_input(self):
        assert format_quantity(7.0) == "7"

    def test_str_input(self):
        assert format_quantity("3.000") == "3"

    def test_none_input_returns_zero(self):
        assert format_quantity(None) == "0"

    def test_no_trailing_dots_or_decimals_in_output(self):
        result = format_quantity(Decimal("1.000"))
        assert "." not in result
        assert result == "1"
