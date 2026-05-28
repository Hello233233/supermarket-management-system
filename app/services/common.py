def format_quantity(value: int | float | str | None) -> str:
    """Convert a quantity value to an integer string representation.

    Phase 22 stores business quantities as integers, so this helper only
    centralizes the string conversion used by JSON and template contexts.
    """
    if value is None:
        return "0"
    text = str(value)
    if text.endswith(".000"):
        return text[:-4]
    if text.endswith(".0"):
        return text[:-2]
    return text
