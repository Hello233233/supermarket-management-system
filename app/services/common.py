from decimal import Decimal


def format_quantity(value: Decimal | int | float | str | None) -> str:
    """Convert a quantity value to an integer string representation.

    All business-layer quantity values are validated as positive integers by
    StockService._normalize() and CheckoutService._aggregate_items(). This
    function converts the Decimal value (e.g. Decimal("5.000")) to a plain
    integer string (e.g. "5") for JSON serialisation and template rendering.
    """
    if value is None:
        return "0"
    return str(int(Decimal(str(value))))
