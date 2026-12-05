
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.schemas.triage_output import (
    TriageOutput,
    Priority,
    Authenticity,
    IdentifierReview,
)
from app.services.triage.confidence_gate import apply_confidence_gate


def test_low_confidence_requires_review():
    result = TriageOutput(
        priority=Priority.P2,
        confidence=0.60,
        authenticity=Authenticity.VERIFIED,
    )

    gated = apply_confidence_gate(result)

    assert gated.requires_human_review is True
    assert gated.priority == Priority.P1


def test_unverified_authenticity_requires_review():
    result = TriageOutput(
        priority=Priority.P2,
        confidence=0.95,
        authenticity=Authenticity.UNVERIFIED,
    )

    gated = apply_confidence_gate(result)

    assert gated.requires_human_review is True
    assert gated.priority == Priority.P1


def test_high_confidence_verified_notice_needs_no_review():
    result = TriageOutput(
        priority=Priority.P2,
        confidence=0.95,
        authenticity=Authenticity.VERIFIED,
    )

    gated = apply_confidence_gate(result)

    assert gated.requires_human_review is False
    assert gated.priority == Priority.P2


def test_p0_is_never_downgraded():
    result = TriageOutput(
        priority=Priority.P0,
        confidence=0.50,
        authenticity=Authenticity.UNVERIFIED,
    )

    gated = apply_confidence_gate(result)

    assert gated.priority == Priority.P0
    assert gated.requires_human_review is True


def test_existing_review_requirement_is_preserved():
    result = TriageOutput(
        priority=Priority.P2,
        confidence=0.95,
        authenticity=Authenticity.VERIFIED,
        requires_human_review=True,
        review_reasons=["Manual review requested"],
    )

    gated = apply_confidence_gate(result)

    assert gated.requires_human_review is True
    assert gated.priority == Priority.P1
    assert "Manual review requested" in gated.review_reasons


def test_suspected_scam_requires_human_review():
    result = TriageOutput(
        priority=Priority.P2,
        confidence=0.95,
        authenticity=Authenticity.SUSPECTED_SCAM,
    )

    gated = apply_confidence_gate(result)

    assert gated.requires_human_review is True
    assert gated.priority == Priority.P1


def test_p3_suspected_scam_escalates_to_p1():
    result = TriageOutput(
        priority=Priority.P3,
        confidence=0.95,
        authenticity=Authenticity.SUSPECTED_SCAM,
    )

    gated = apply_confidence_gate(result)

    assert gated.priority == Priority.P1
    assert gated.requires_human_review is True


def test_p3_low_confidence_escalates_to_p1():
    result = TriageOutput(
        priority=Priority.P3,
        confidence=0.50,
        authenticity=Authenticity.VERIFIED,
    )

    gated = apply_confidence_gate(result)

    assert gated.priority == Priority.P1
    assert gated.requires_human_review is True


def test_p0_suspected_scam_remains_p0():
    result = TriageOutput(
        priority=Priority.P0,
        confidence=0.95,
        authenticity=Authenticity.SUSPECTED_SCAM,
    )

    gated = apply_confidence_gate(result)

    assert gated.priority == Priority.P0
    assert gated.requires_human_review is True


def test_repeated_gate_does_not_duplicate_review_reasons():
    result = TriageOutput(
        priority=Priority.P2,
        confidence=0.50,
        authenticity=Authenticity.UNVERIFIED,
    )

    first_result = apply_confidence_gate(result)
    second_result = apply_confidence_gate(first_result)

    assert len(second_result.review_reasons) == len(
        set(second_result.review_reasons)
    )


def test_unverified_identifier_requires_review():
    result = TriageOutput(
        priority=Priority.P2,
        confidence=0.95,
        authenticity=Authenticity.VERIFIED,
        identifier_reviews=[
            IdentifierReview(
                identifier_type="CNR",
                identifier_value="ABC123",
                verification_status="UNVERIFIED",
            )
        ],
    )

    gated = apply_confidence_gate(result)

    assert gated.requires_human_review is True
    assert gated.priority == Priority.P1
    assert any("CNR" in reason for reason in gated.review_reasons)


def test_not_found_identifier_requires_review():
    result = TriageOutput(
        priority=Priority.P2,
        confidence=0.95,
        authenticity=Authenticity.VERIFIED,
        identifier_reviews=[
            IdentifierReview(
                identifier_type="GSTIN",
                identifier_value="INVALID123",
                verification_status="NOT_FOUND",
            )
        ],
    )

    gated = apply_confidence_gate(result)

    assert gated.requires_human_review is True
    assert gated.priority == Priority.P1


def test_not_checked_identifier_requires_review():
    result = TriageOutput(
        priority=Priority.P3,
        confidence=0.95,
        authenticity=Authenticity.VERIFIED,
        identifier_reviews=[
            IdentifierReview(
                identifier_type="DIN",
                identifier_value="12345678",
                verification_status="NOT_CHECKED",
            )
        ],
    )

    gated = apply_confidence_gate(result)

    assert gated.requires_human_review is True
    assert gated.priority == Priority.P1


def test_verified_identifier_does_not_trigger_review():
    result = TriageOutput(
        priority=Priority.P2,
        confidence=0.95,
        authenticity=Authenticity.VERIFIED,
        identifier_reviews=[
            IdentifierReview(
                identifier_type="CNR",
                identifier_value="ABC123",
                verification_status="VERIFIED",
            )
        ],
    )

    gated = apply_confidence_gate(result)

    assert gated.requires_human_review is False
    assert gated.priority == Priority.P2
