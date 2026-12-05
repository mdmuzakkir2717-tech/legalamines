
"""Convert internal OCR results into the existing LegalAmines triage schema."""

from __future__ import annotations

from app.schemas.forensic_input import (
    AttachmentForensicResult,
    IdentifierResult,
    DateResult,
    MonetaryClaim,
    AuthenticityResult,
    TriageSignalsInput,
)
from app.services.forensic_ocr.schemas import ForensicOutput


# The OCR module and triage module use slightly different status names.
IDENTIFIER_STATUS_MAP = {
    "VERIFIED": "VERIFIED",
    "NOT_FOUND": "NOT_FOUND",
    "UNVERIFIED": "UNVERIFIED",
    "INVALID": "UNVERIFIED",
}

AUTHENTICITY_STATUS_MAP = {
    "VERIFIED": "VERIFIED",
    "LIKELY_AUTHENTIC": "LIKELY_AUTHENTIC",
    "UNVERIFIED": "UNVERIFIED",
    "SUSPICIOUS": "UNVERIFIED",
    "SUSPECTED_SCAM": "SUSPECTED_SCAM",
    "FAILED": "UNVERIFIED",
}


def convert_identifier(identifier) -> IdentifierResult:
    """Convert one OCR identifier into the triage identifier schema."""

    original_status = identifier.verification_status

    status = IDENTIFIER_STATUS_MAP.get(
        original_status,
        "UNVERIFIED",
    )

    evidence = identifier.evidence or None

    if original_status == "INVALID":
        invalid_reason = "OCR module marked this identifier as invalid."

        if evidence:
            evidence = f"{evidence} {invalid_reason}"
        else:
            evidence = invalid_reason

    return IdentifierResult(
        type=identifier.type,
        value=identifier.value,
        verification_status=status,
        evidence=evidence,
    )


def convert_date(date) -> DateResult:
    """Convert one extracted date into the triage date schema."""

    return DateResult(
        value=date.value,
        type=date.type,
        source_text=getattr(date, "source_text", None),
    )


def convert_monetary_claim(claim) -> MonetaryClaim:
    """Convert a monetary claim into the triage monetary schema."""

    return MonetaryClaim(
        amount=float(claim.amount),
        currency=claim.currency.strip().upper(),
    )


def convert_authenticity(authenticity) -> AuthenticityResult:
    """
    Convert OCR authenticity assessment into the triage schema.

    SUSPICIOUS is deliberately mapped to UNVERIFIED.
    Suspicious processing signals alone do not establish a scam.
    """

    original_status = authenticity.status

    status = AUTHENTICITY_STATUS_MAP.get(
        original_status,
        "UNVERIFIED",
    )

    reasons = list(authenticity.reasons or [])

    if original_status == "SUSPICIOUS":
        reasons.append(
            "The OCR module identified suspicious indicators, "
            "but these alone do not establish that the document is a scam."
        )

    elif original_status == "FAILED":
        reasons.append(
            "The OCR authenticity assessment failed. "
            "Authenticity could not be established."
        )

    return AuthenticityResult(
        status=status,
        reasons=list(dict.fromkeys(reasons)),
    )


def convert_forensic_output_to_attachment(
    *,
    attachment_id: str,
    filename: str,
    forensic_output: ForensicOutput,
) -> AttachmentForensicResult:
    """
    Convert one document's OCR output into the existing
    AttachmentForensicResult expected by LegalAmines triage.

    The attachment ID and filename must come from the ingestion layer.
    This function never generates new identifiers.
    """

    if not attachment_id:
        raise ValueError("attachment_id cannot be empty")

    if not filename:
        raise ValueError("filename cannot be empty")

    return AttachmentForensicResult(
        attachment_id=str(attachment_id),
        filename=filename,
        processing_status=forensic_output.processing_status,
        extracted_text=forensic_output.extracted_text or "",

        identifiers=[
            convert_identifier(identifier)
            for identifier in forensic_output.identifiers
        ],

        dates=[
            convert_date(date)
            for date in forensic_output.dates
        ],

        monetary_claims=[
            convert_monetary_claim(claim)
            for claim in forensic_output.monetary_claims
        ],

        statutory_sections=list(
            forensic_output.statutory_sections or []
        ),

        authenticity=convert_authenticity(
            forensic_output.authenticity
        ),

        # Document-level OCR does not independently determine
        # message-level triage signals such as court summons.
        # These remain false until a dedicated signal classifier
        # is implemented and validated.
        triage_signals=TriageSignalsInput(),

        warnings=list(forensic_output.warnings or []),
    )
