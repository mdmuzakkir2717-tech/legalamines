
from app.schemas.triage_output import (
    TriageOutput,
    Priority,
    Authenticity,
)


MIN_CONFIDENCE = 0.85


def apply_confidence_gate(result: TriageOutput) -> TriageOutput:
    review_reasons = list(result.review_reasons)
    requires_review = result.requires_human_review

    def add_review_reason(reason: str) -> None:
        nonlocal requires_review
        requires_review = True
        if reason not in review_reasons:
            review_reasons.append(reason)

    # Rule 1: Low confidence requires human review
    if result.confidence < MIN_CONFIDENCE:
        add_review_reason(
            f"Confidence below minimum threshold of {MIN_CONFIDENCE}"
        )

    # Rule 2: Unverified authenticity requires human review
    if result.authenticity == Authenticity.UNVERIFIED:
        add_review_reason("Notice authenticity could not be verified")

    elif result.authenticity == Authenticity.SUSPECTED_SCAM:
        add_review_reason(
            "Potential scam or impersonation requires human review"
        )

    # Rule 3: Any identifier not verified requires human review
    for identifier in result.identifier_reviews:
        if identifier.verification_status != "VERIFIED":
            add_review_reason(
                f"{identifier.identifier_type} identifier "
                f"({identifier.identifier_value}) has status "
                f"{identifier.verification_status}"
            )

    # Rule 4: Human review must not allow a notice to fall below P1
    priority = result.priority

    if requires_review and priority in (Priority.P2, Priority.P3):
        priority = Priority.P1

    return result.model_copy(
        update={
            "priority": priority,
            "requires_human_review": requires_review,
            "review_reasons": review_reasons,
        }
    )
