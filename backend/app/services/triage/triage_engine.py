from datetime import date

from app.schemas.triage_output import (
    TriageOutput,
    Priority,
    Authenticity,
    IdentifierReview,
)
from app.services.triage.deterministic_rules import (
    TriageSignals,
    apply_deterministic_rules,
)
from app.services.triage.llm_classifier import classify_notice
from app.services.triage.confidence_gate import apply_confidence_gate
from app.services.triage.forensic_adapter import AUTHENTICITY_RANK


PRIORITY_RANK = {
    Priority.P0: 0,
    Priority.P1: 1,
    Priority.P2: 2,
    Priority.P3: 3,
}


def combine_authenticity(
    gemini_authenticity: Authenticity,
    forensic_authenticity: Authenticity | None,
) -> Authenticity:
    """
    Return the more concerning authenticity assessment.
    """

    if forensic_authenticity is None:
        return gemini_authenticity

    return max(
        [gemini_authenticity, forensic_authenticity],
        key=lambda status: AUTHENTICITY_RANK[status],
    )


def run_triage(
    subject: str,
    body_text: str,
    signals: TriageSignals,
    today: date | None = None,
    identifier_reviews: list[IdentifierReview] | None = None,
    forensic_authenticity: Authenticity | None = None,
    forensic_review_reasons: list[str] | None = None,
) -> TriageOutput:

    identifier_reviews = identifier_reviews or []
    forensic_review_reasons = forensic_review_reasons or []

    # Step 1: Apply deterministic rules
    rule_result = apply_deterministic_rules(signals, today)

    # Step 2: Attempt Gemini classification
    try:
        gemini_result = classify_notice(subject, body_text)

    except Exception as exc:
        fallback_result = TriageOutput(
            priority=Priority(rule_result.recommended_priority),
            confidence=0.0,
            authenticity=combine_authenticity(
                Authenticity.UNVERIFIED,
                forensic_authenticity,
            ),
            reasons=rule_result.reasons + [
                "AI classification could not be completed"
            ],
            requires_human_review=True,
            review_reasons=[
                f"Gemini classification failed: {type(exc).__name__}",
                "Manual review required because AI classification is unavailable",
            ] + forensic_review_reasons,
            identifier_reviews=identifier_reviews,
        )

        return apply_confidence_gate(fallback_result)

    # Step 3: Combine deterministic and Gemini priority
    final_priority = min(
        [rule_result.recommended_priority, gemini_result.priority],
        key=lambda priority: PRIORITY_RANK[Priority(priority)],
    )

    # P3 requires agreement from both systems
    if (
        rule_result.recommended_priority == "P3"
        and gemini_result.priority == Priority.P3
    ):
        final_priority = Priority.P3

    reasons = rule_result.reasons + gemini_result.reasons

    combined_result = TriageOutput(
        priority=final_priority,
        confidence=gemini_result.confidence,
        authenticity=combine_authenticity(
            gemini_result.authenticity,
            forensic_authenticity,
        ),
        reasons=reasons,
        requires_human_review=bool(forensic_review_reasons),
        review_reasons=forensic_review_reasons,
        identifier_reviews=identifier_reviews,
    )

    # Step 4: Enforce confidence and human-review safety gate
    return apply_confidence_gate(combined_result)