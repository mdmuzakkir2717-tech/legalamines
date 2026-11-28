"""Rule-based extraction of common Indian legal/document identifiers.

Extraction only finds candidate strings. It does not establish that an identifier
is genuine; use registry_verifier.py for an independent verification attempt.
"""

from __future__ import annotations
import re

PATTERNS = {
    "CNR": re.compile(r"\b[A-Z]{4}\d{12}\b", re.IGNORECASE),
    "GSTIN": re.compile(
        r"\b\d{2}[A-Z]{5}\d{4}[A-Z][A-Z0-9]Z[A-Z0-9]\b", re.IGNORECASE
    ),
    "PAN": re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b", re.IGNORECASE),
    "DIN": re.compile(r"\bDIN\s*[:#-]?\s*([A-Z0-9/-]{6,30})\b", re.IGNORECASE),
    "CASE_NUMBER": re.compile(
        r"\b(?:case\s*(?:no|number)|petition\s*no|appeal\s*no)\.?\s*[:#-]?\s*"
        r"([A-Z0-9./() -]{3,40})",
        re.IGNORECASE,
    ),
    "NOTICE_NUMBER": re.compile(
        r"\b(?:notice|reference|ref)\s*(?:no|number|id)\.?\s*[:#-]?\s*"
        r"([A-Z0-9./-]{4,40})",
        re.IGNORECASE,
    ),
}


def extract_identifiers(text: str) -> list[dict[str, str]]:
    found: list[dict[str, str]] = []
    seen: set[tuple[str, str]] = set()

    for kind, pattern in PATTERNS.items():
        for match in pattern.finditer(text or ""):
            value = (match.group(1) if match.lastindex else match.group(0)).strip()
            value = re.sub(r"\s+", " ", value).strip(" .,:;")
            key = (kind, value.upper())
            if value and key not in seen:
                seen.add(key)
                found.append({
                    "type": kind,
                    "value": value,
                    "verification_status": "UNVERIFIED",
                    "evidence": "Candidate identifier extracted from document text; not yet verified.",
                })
    return found
