"""Extract monetary amounts with a conservative currency mapping."""

from __future__ import annotations
import re
from decimal import Decimal, InvalidOperation

AMOUNT_RE = re.compile(
    r"(?P<prefix>INR|Rs\.?|Rupees?|₹|\$|USD|EUR|€)\s*"
    r"(?P<amount>\d[\d,]*(?:\.\d{1,2})?)"
    r"|(?P<amount2>\d[\d,]*(?:\.\d{1,2})?)\s*(?P<suffix>INR|USD|EUR)",
    re.IGNORECASE,
)

CURRENCY_MAP = {
    "INR": "INR", "RS": "INR", "RS.": "INR", "RUPEE": "INR",
    "RUPEES": "INR", "₹": "INR", "$": "USD", "USD": "USD",
    "€": "EUR", "EUR": "EUR",
}


def extract_monetary_claims(text: str) -> list[dict[str, int | float | str]]:
    results = []
    seen = set()
    for match in AMOUNT_RE.finditer(text or ""):
        raw_amount = match.group("amount") or match.group("amount2")
        raw_currency = match.group("prefix") or match.group("suffix") or ""
        currency = CURRENCY_MAP.get(raw_currency.upper(), CURRENCY_MAP.get(raw_currency, None))
        if not currency:
            continue
        try:
            amount = Decimal(raw_amount.replace(",", ""))
        except InvalidOperation:
            continue
        key = (str(amount), currency)
        if key in seen:
            continue
        seen.add(key)
        numeric: int | float = int(amount) if amount == amount.to_integral_value() else float(amount)
        results.append({"amount": numeric, "currency": currency})
    return results
