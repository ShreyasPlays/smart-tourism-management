"""Shared formatting helpers for Indian currency grouping and natural pluralization."""


def format_inr(amount, decimals=0, symbol="₹"):
    """Format a number using Indian digit grouping (e.g. 2887196 -> ₹28,87,196)."""
    value = float(amount or 0)
    sign = "-" if value < 0 else ""
    value = abs(value)

    if decimals > 0:
        formatted = f"{value:.{decimals}f}"
        int_part, frac_part = formatted.split(".")
        frac_str = f".{frac_part}"
    else:
        int_part = str(int(round(value)))
        frac_str = ""

    if len(int_part) > 3:
        last_three = int_part[-3:]
        rest = int_part[:-3]
        groups = []
        while len(rest) > 2:
            groups.insert(0, rest[-2:])
            rest = rest[:-2]
        if rest:
            groups.insert(0, rest)
        int_part = ",".join(groups) + "," + last_three

    return f"{sign}{symbol}{int_part}{frac_str}"


def plural(count, singular, plural_form=None):
    """Return e.g. '1 night' or '3 nights' without awkward '(s)' suffixes."""
    n = int(count)
    word = singular if n == 1 else (plural_form or f"{singular}s")
    return f"{n} {word}"
