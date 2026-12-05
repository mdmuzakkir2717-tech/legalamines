"""Extract explicit statutory section references without interpreting the law."""

from __future__ import annotations
import re

SECTION_RE = re.compile(
    r"\b(?:section|sec\.?|article|rule|regulation)\s+"
    r"\d+[A-Za-z]?(?:\s*\([^)]+\))?"
    r"(?:\s+of\s+(?:the\s+)?"
    r"[A-Z][A-Za-z0-9(),.&' -]{2,100}?)"
    r"(?=(?:,|;|\.|\n|$))",
    re.IGNORECASE,
)


def extract_statutory_sections(text: str) -> list[str]:
    results = []
    seen = set()
    for match in SECTION_RE.finditer(text or ""):
        value = re.sub(r"\s+", " ", match.group(0)).strip(" ,;.")
        key = value.casefold()
        if key not in seen:
            seen.add(key)
            results.append(value)
    return results
