"""Extract dates and classify common legal date contexts.

This is a conservative baseline. Relative dates and ambiguous numeric dates are
not guessed. Production use should add locale-aware parsing and human review.
"""

from __future__ import annotations
from datetime import datetime
import re

MONTHS = (
    "January|February|March|April|May|June|July|August|September|October|November|December"
)
DATE_PATTERNS = [
    re.compile(r"\b\d{4}-\d{2}-\d{2}\b"),
    re.compile(rf"\b\d{{1,2}}\s+(?:{MONTHS})\s+\d{{4}}\b", re.IGNORECASE),
    re.compile(rf"\b(?:{MONTHS})\s+\d{{1,2}},?\s+\d{{4}}\b", re.IGNORECASE),
]

CONTEXTS = [
    ("response_deadline", re.compile(r"(?:reply|respond|response|comply|within)\D{0,70}$", re.I)),
    ("hearing_date", re.compile(r"(?:hearing|appear|listed|court on)\D{0,70}$", re.I)),
    ("notice_date", re.compile(r"(?:dated|date of notice|issued on)\D{0,70}$", re.I)),
    ("order_date", re.compile(r"(?:order dated|pronounced on)\D{0,70}$", re.I)),
    ("filing_date", re.compile(r"(?:filed on|filing date)\D{0,70}$", re.I)),
]


def _normalise_date(value: str) -> str | None:
    for fmt in ("%Y-%m-%d", "%d %B %Y", "%B %d, %Y", "%B %d %Y"):
        try:
            return datetime.strptime(value, fmt).date().isoformat()
        except ValueError:
            pass
    return None


def extract_dates(text: str) -> list[dict[str, str]]:
    results: list[dict[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for pattern in DATE_PATTERNS:
        for match in pattern.finditer(text or ""):
            normalised = _normalise_date(match.group(0))
            if not normalised:
                continue
            prefix = (text[max(0, match.start() - 90):match.start()]).lower()
            date_type = "document_date"
            for candidate_type, context_pattern in CONTEXTS:
                if context_pattern.search(prefix):
                    date_type = candidate_type
                    break
            key = (normalised, date_type)
            if key not in seen:
                seen.add(key)
                results.append({"value": normalised, "type": date_type})
    return results
