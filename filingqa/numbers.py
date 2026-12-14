"""One place for turning model text into a number."""
from __future__ import annotations

import re

NUMBER_RE = re.compile(r"-?\d[\d,]*\.?\d*")


def parse_number(text) -> float | None:
    """First number in a value or sentence ('1,234.5' -> 1234.5). Bare years (1900-2100 written without a
    comma or decimal) are skipped when another number is present, so 'in 2026 sales were 478,834' gives 478834."""
    if text is None or isinstance(text, bool):
        return None
    if isinstance(text, (int, float)):
        return float(text)
    found = [m.group(0) for m in NUMBER_RE.finditer(str(text))]
    values = []
    for tok in found:
        try:
            values.append((tok, float(tok.replace(",", "").rstrip("."))))
        except ValueError:
            continue
    if not values:
        return None
    for tok, v in values:
        is_year = tok.isdigit() and len(tok) == 4 and 1900 <= v <= 2100
        if not is_year:
            return v
    return values[0][1]
