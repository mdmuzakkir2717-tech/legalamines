"""Normalise trusted email authentication results supplied by ingestion.

This module does not independently perform SPF/DKIM/DMARC validation. Those
checks must be performed by the receiving mail infrastructure on the raw email.
"""

from __future__ import annotations

ALLOWED_RESULTS = {"PASS", "FAIL", "NONE", "NEUTRAL", "SOFTFAIL", "TEMPERROR", "PERMERROR", "UNKNOWN"}


def analyse_headers(headers: dict | None) -> dict:
    headers = headers or {}

    def result(name: str) -> str:
        value = str(headers.get(name, "UNKNOWN")).upper()
        return value if value in ALLOWED_RESULTS else "UNKNOWN"

    sender_domain = str(headers.get("sender_domain", "")).strip().lower()
    mismatch = headers.get("reply_to_mismatch", None)
    if not isinstance(mismatch, bool):
        mismatch = False

    return {
        "spf": result("spf"),
        "dkim": result("dkim"),
        "dmarc": result("dmarc"),
        "sender_domain": sender_domain,
        "reply_to_mismatch": mismatch,
    }
