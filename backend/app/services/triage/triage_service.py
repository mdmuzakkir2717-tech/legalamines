from datetime import date

from app.schemas.forensic_input import ForensicAnalysisResult
from app.schemas.triage_output import (
    TriageOutput,
    Priority,
    Authenticity,
)
from app.services.triage.forensic_adapter import (
    convert_forensic_result_to_signals,
    extract_identifier_reviews,
    aggregate_forensic_authenticity,
    extract_forensic_review_reasons,
)
from app.services.triage.deterministic_rules import apply_deterministic_rules
from app.services.triage.confidence_gate import apply_confidence_gate
from app.services.triage.triage_engine import run_triage


def run_triage_from_forensic_result(
    subject: str,
    forensic_result: ForensicAnalysisResult,
    company_claim_threshold: float | None = None,
    today: date | None = None,
) -> TriageOutput:
    """
    Public entry point for the triage module.

    Accepts structured forensic output and returns a
    confidence-gated triage decision.
    """

    if not isinstance(forensic_result, ForensicAnalysisResult):
        raise TypeError(
            "forensic_result must be a ForensicAnalysisResult instance"
        )

    if not subject or not subject.strip():
        raise ValueError("Email subject cannot be empty")

    signals = convert_forensic_result_to_signals(
        forensic_result,
        company_claim_threshold=company_claim_threshold,
    )

    identifier_reviews = extract_identifier_reviews(forensic_result)

    forensic_authenticity = aggregate_forensic_authenticity(
        forensic_result
    )

    forensic_review_reasons = extract_forensic_review_reasons(
        forensic_result
    )

    # FAILED: do not send incomplete forensic content to Gemini.
    if forensic_result.processing_status == "FAILED":
        rule_result = apply_deterministic_rules(signals, today)

        failed_result = TriageOutput(
            priority=Priority(rule_result.recommended_priority),
            confidence=0.0,
            authenticity=Authenticity.UNVERIFIED,
            reasons=rule_result.reasons + [
                "Forensic processing failed; automated classification skipped"
            ],
            requires_human_review=True,
            review_reasons=forensic_review_reasons + [
                "Manual review required because forensic processing failed"
            ],
            identifier_reviews=identifier_reviews,
        )

        return apply_confidence_gate(failed_result)

    # COMPLETED and PARTIAL: run normal triage.
    result = run_triage(
        subject=subject,
        body_text=forensic_result.email_text,
        signals=signals,
        today=today,
        identifier_reviews=identifier_reviews,
        forensic_authenticity=forensic_authenticity,
        forensic_review_reasons=forensic_review_reasons,
    )

    # PARTIAL processing always requires human review.
    if forensic_result.processing_status == "PARTIAL":
        result = result.model_copy(
            update={
                "requires_human_review": True,
                "review_reasons": list(dict.fromkeys(
                    result.review_reasons + [
                        "Manual review required because forensic processing was partial"
                    ]
                )),
            }
        )

        result = apply_confidence_gate(result)

    return result