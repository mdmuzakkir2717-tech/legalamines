"""Conservative aggregation of authenticity signals."""

from __future__ import annotations


def assess_authenticity(
    *,
    file_valid: bool,
    header_analysis: dict,
    identifiers: list[dict],
    warnings: list[str],
) -> dict:
    reasons: list[str] = []

    if not file_valid:
        reasons.append("The uploaded file failed validation.")

    failed_email_checks = [
        key.upper() for key in ("spf", "dkim", "dmarc")
        if header_analysis.get(key, "UNKNOWN") == "FAIL"
    ]
    if failed_email_checks:
        reasons.append(
            "Email authentication failure(s): " + ", ".join(failed_email_checks)
        )

    if header_analysis.get("reply_to_mismatch"):
        reasons.append("Reply-To address differs from the sender address.")

    verified_count = sum(
        item.get("verification_status") == "VERIFIED" for item in identifiers
    )
    if identifiers and verified_count == 0:
        reasons.append("No extracted identifier has been independently verified.")

    if warnings:
        reasons.append("One or more processing or verification warnings were recorded.")

    # A positive status requires independent, authoritative verification logic.
    # This baseline deliberately never declares a document VERIFIED.
    if not file_valid or failed_email_checks or header_analysis.get("reply_to_mismatch"):
        status = "SUSPICIOUS"
    else:
        status = "UNVERIFIED"

    return {"status": status, "reasons": reasons}
