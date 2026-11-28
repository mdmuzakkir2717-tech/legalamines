"""Registry verification adapter.

No registry is queried by default. Inject a verifier callable backed by an
authorised, reliable source. Never mark a candidate VERIFIED based on regex alone.
"""

from __future__ import annotations
from collections.abc import Callable
from typing import Any

Verifier = Callable[[str, str], dict[str, Any]]


class RegistryVerifier:
    def __init__(self, verifier: Verifier | None = None):
        self._verifier = verifier

    def verify(self, identifier_type: str, value: str) -> dict[str, str]:
        if self._verifier is None:
            return {
                "verification_status": "UNVERIFIED",
                "evidence": "No authoritative registry integration is configured.",
            }

        try:
            result = self._verifier(identifier_type, value)
            status = str(result.get("verification_status", "UNVERIFIED")).upper()
            allowed = {"VERIFIED", "UNVERIFIED", "INVALID", "NOT_FOUND"}
            if status not in allowed:
                status = "UNVERIFIED"
            evidence = str(result.get("evidence", "No verification evidence returned."))
            return {"verification_status": status, "evidence": evidence}
        except Exception as exc:
            return {
                "verification_status": "UNVERIFIED",
                "evidence": f"Registry verification unavailable: {type(exc).__name__}.",
            }

    def verify_many(self, identifiers: list[dict[str, str]]) -> list[dict[str, str]]:
        output = []
        for item in identifiers:
            result = self.verify(item["type"], item["value"])
            output.append({**item, **result})
        return output
