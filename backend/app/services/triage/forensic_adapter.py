from datetime import date

from app.schemas.forensic_input import ForensicAnalysisResult
from app.schemas.triage_output import (
    Authenticity,
    IdentifierReview,
)
from app.services.triage.deterministic_rules import TriageSignals


AUTHENTICITY_RANK = {
    Authenticity.VERIFIED: 0,
    Authenticity.LIKELY_AUTHENTIC: 1,
    Authenticity.UNVERIFIED: 2,
    Authenticity.SUSPECTED_SCAM: 3,
}


def convert_forensic_result_to_signals(
    forensic_result: ForensicAnalysisResult,
    company_claim_threshold: float | None = None,
) -> TriageSignals:
    all_dates = []
    all_claims = []

    court_summons = False
    regulatory_notice = False
    statutory_demand = False
    confirmed_noise = False

    for attachment in forensic_result.attachments:
        all_dates.extend(attachment.dates)
        all_claims.extend(attachment.monetary_claims)

        court_summons |= attachment.triage_signals.court_summons_detected
        regulatory_notice |= attachment.triage_signals.regulatory_notice_detected
        statutory_demand |= attachment.triage_signals.statutory_demand_detected
        confirmed_noise |= attachment.triage_signals.confirmed_noise

    deadlines = [
        item.value
        for item in all_dates
        if item.type == "response_deadline"
    ]

    parsed_deadline = (
        date.fromisoformat(min(deadlines))
        if deadlines
        else None
    )

    claim_amount = None

    if all_claims and company_claim_threshold is not None:
        currencies = {claim.currency.upper() for claim in all_claims}

        if len(currencies) != 1:
            raise ValueError(
                "Cannot compare claims in different currencies"
            )

        claim_amount = max(claim.amount for claim in all_claims)

    return TriageSignals(
        deadline_date=parsed_deadline,
        claim_amount=claim_amount,
        company_claim_threshold=company_claim_threshold,
        court_summons_detected=court_summons,
        regulatory_notice_detected=regulatory_notice,
        statutory_demand_detected=statutory_demand,
        confirmed_noise=confirmed_noise,
    )


def extract_identifier_reviews(
    forensic_result: ForensicAnalysisResult,
) -> list[IdentifierReview]:
    identifier_reviews = []

    for attachment in forensic_result.attachments:
        for identifier in attachment.identifiers:
            identifier_reviews.append(
                IdentifierReview(
                    identifier_type=identifier.type,
                    identifier_value=identifier.value,
                    verification_status=identifier.verification_status,
                    evidence=identifier.evidence,
                )
            )

    return identifier_reviews


def aggregate_forensic_authenticity(
    forensic_result: ForensicAnalysisResult,
) -> Authenticity | None:
    """
    Return the most concerning attachment authenticity verdict.
    Return None when no attachment has been analyzed.
    """

    if not forensic_result.attachments:
        return None

    statuses = [
        Authenticity(attachment.authenticity.status)
        for attachment in forensic_result.attachments
    ]

    return max(statuses, key=lambda status: AUTHENTICITY_RANK[status])


def extract_forensic_review_reasons(
    forensic_result: ForensicAnalysisResult,
) -> list[str]:
    """
    Collect forensic findings that require human attention.
    """

    reasons = []
    header = forensic_result.header_analysis

    if forensic_result.processing_status != "COMPLETED":
        reasons.append(
            f"Forensic processing status: {forensic_result.processing_status}"
        )

    if header.spf == "FAIL":
        reasons.append("SPF authentication failed")

    if header.dkim == "FAIL":
        reasons.append("DKIM authentication failed")

    if header.dmarc == "FAIL":
        reasons.append("DMARC authentication failed")

    if header.reply_to_mismatch:
        reasons.append("Sender and Reply-To addresses do not match")

    if header.lookalike_domain:
        reasons.append("Potential lookalike or impersonation domain detected")

    for attachment in forensic_result.attachments:
        if attachment.processing_status != "COMPLETED":
            reasons.append(
                f"Attachment {attachment.filename} processing status: "
                f"{attachment.processing_status}"
            )

        status = attachment.authenticity.status

        if status == "UNVERIFIED":
            reasons.append(
                f"Authenticity of attachment {attachment.filename} "
                "could not be verified"
            )
            reasons.extend(attachment.authenticity.reasons)

        elif status == "SUSPECTED_SCAM":
            reasons.append(
                f"Attachment {attachment.filename} was flagged as "
                "a suspected scam"
            )
            reasons.extend(attachment.authenticity.reasons)

    return list(dict.fromkeys(reasons))