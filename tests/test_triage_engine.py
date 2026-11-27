
import sys
from datetime import date
from pathlib import Path
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.schemas.triage_output import (
    Priority,
    Authenticity,
    IdentifierReview,
)
from app.services.triage.deterministic_rules import TriageSignals
from app.services.triage.llm_classifier import GeminiClassification
from app.services.triage.triage_engine import run_triage


def mock_gemini_result(
    priority=Priority.P2,
    confidence=0.95,
    authenticity=Authenticity.VERIFIED,
):
    return GeminiClassification(
        priority=priority,
        confidence=confidence,
        authenticity=authenticity,
        reasons=["Gemini classification reason"],
    )


@patch("app.services.triage.triage_engine.classify_notice")
def test_urgent_deadline_overrides_gemini_p2(mock_classify):
    mock_classify.return_value = mock_gemini_result(Priority.P2)

    signals = TriageSignals(deadline_date=date(2026, 11, 28))

    result = run_triage(
        "Notice", "Legal notice", signals, today=date(2026, 11, 27)
    )

    assert result.priority == Priority.P0


@patch("app.services.triage.triage_engine.classify_notice")
def test_gemini_p1_is_preserved(mock_classify):
    mock_classify.return_value = mock_gemini_result(Priority.P1)

    result = run_triage("Notice", "Legal notice", TriageSignals())

    assert result.priority == Priority.P1


@patch("app.services.triage.triage_engine.classify_notice")
def test_low_confidence_requires_human_review(mock_classify):
    mock_classify.return_value = mock_gemini_result(
        Priority.P2, confidence=0.50
    )

    result = run_triage("Notice", "Legal notice", TriageSignals())

    assert result.requires_human_review is True
    assert result.priority == Priority.P1


@patch("app.services.triage.triage_engine.classify_notice")
def test_unverified_notice_requires_human_review(mock_classify):
    mock_classify.return_value = mock_gemini_result(
        Priority.P2, authenticity=Authenticity.UNVERIFIED
    )

    result = run_triage("Notice", "Legal notice", TriageSignals())

    assert result.requires_human_review is True
    assert result.priority == Priority.P1


@patch("app.services.triage.triage_engine.classify_notice")
def test_p3_requires_both_systems_to_agree(mock_classify):
    mock_classify.return_value = mock_gemini_result(Priority.P3)

    signals = TriageSignals(confirmed_noise=True)

    result = run_triage("Newsletter", "Advertisement", signals)

    assert result.priority == Priority.P3


@patch("app.services.triage.triage_engine.classify_notice")
def test_gemini_failure_preserves_p0(mock_classify):
    mock_classify.side_effect = ConnectionError("API unavailable")

    signals = TriageSignals(deadline_date=date(2026, 11, 28))

    result = run_triage(
        "Urgent notice", "Legal notice", signals, today=date(2026, 11, 27)
    )

    assert result.priority == Priority.P0
    assert result.requires_human_review is True
    assert result.authenticity == Authenticity.UNVERIFIED
    assert result.confidence == 0.0


@patch("app.services.triage.triage_engine.classify_notice")
def test_gemini_failure_escalates_p2_to_p1(mock_classify):
    mock_classify.side_effect = ConnectionError("API unavailable")

    result = run_triage("Notice", "Legal notice", TriageSignals())

    assert result.priority == Priority.P1
    assert result.requires_human_review is True
    assert result.authenticity == Authenticity.UNVERIFIED


@patch("app.services.triage.triage_engine.classify_notice")
def test_gemini_failure_preserves_deterministic_p1(mock_classify):
    mock_classify.side_effect = RuntimeError("API unavailable")

    signals = TriageSignals(court_summons_detected=True)

    result = run_triage("Court notice", "Summons", signals)

    assert result.priority == Priority.P1
    assert result.requires_human_review is True


@patch("app.services.triage.triage_engine.classify_notice")
def test_gemini_failure_reason_is_recorded(mock_classify):
    mock_classify.side_effect = ConnectionError("API unavailable")

    result = run_triage("Notice", "Legal notice", TriageSignals())

    assert any(
        "AI classification could not be completed" in reason
        for reason in result.reasons
    )
    assert any(
        "ConnectionError" in reason
        for reason in result.review_reasons
    )


@patch("app.services.triage.triage_engine.classify_notice")
def test_identifier_review_is_preserved_when_gemini_succeeds(mock_classify):
    mock_classify.return_value = mock_gemini_result()

    identifier = IdentifierReview(
        identifier_type="CNR",
        identifier_value="ABC123",
        verification_status="NOT_FOUND",
    )

    result = run_triage(
        "Notice",
        "Legal notice",
        TriageSignals(),
        identifier_reviews=[identifier],
    )

    assert result.identifier_reviews == [identifier]
    assert result.requires_human_review is True
    assert result.priority == Priority.P1


@patch("app.services.triage.triage_engine.classify_notice")
def test_identifier_review_is_preserved_when_gemini_fails(mock_classify):
    mock_classify.side_effect = ConnectionError("API unavailable")

    identifier = IdentifierReview(
        identifier_type="GSTIN",
        identifier_value="INVALID123",
        verification_status="NOT_CHECKED",
    )

    result = run_triage(
        "Notice",
        "Legal notice",
        TriageSignals(),
        identifier_reviews=[identifier],
    )

    assert result.identifier_reviews == [identifier]
    assert result.requires_human_review is True
    assert result.priority == Priority.P1
    assert any(
        "GSTIN" in reason for reason in result.review_reasons
    )
@patch("app.services.triage.triage_engine.classify_notice")
def test_forensic_suspected_scam_overrides_gemini_verified(mock_classify):
    mock_classify.return_value = mock_gemini_result(
        authenticity=Authenticity.VERIFIED
    )

    result = run_triage(
        "Notice",
        "Legal notice",
        TriageSignals(),
        forensic_authenticity=Authenticity.SUSPECTED_SCAM,
    )

    assert result.authenticity == Authenticity.SUSPECTED_SCAM
    assert result.requires_human_review is True


@patch("app.services.triage.triage_engine.classify_notice")
def test_forensic_unverified_overrides_gemini_likely_authentic(mock_classify):
    mock_classify.return_value = mock_gemini_result(
        authenticity=Authenticity.LIKELY_AUTHENTIC
    )

    result = run_triage(
        "Notice",
        "Legal notice",
        TriageSignals(),
        forensic_authenticity=Authenticity.UNVERIFIED,
    )

    assert result.authenticity == Authenticity.UNVERIFIED
    assert result.requires_human_review is True


@patch("app.services.triage.triage_engine.classify_notice")
def test_forensic_review_reasons_force_human_review(mock_classify):
    mock_classify.return_value = mock_gemini_result(
        confidence=0.99,
        authenticity=Authenticity.VERIFIED,
    )

    forensic_reasons = [
        "DMARC authentication failed",
        "Potential lookalike or impersonation domain detected",
    ]

    result = run_triage(
        "Notice",
        "Legal notice",
        TriageSignals(),
        forensic_review_reasons=forensic_reasons,
    )

    assert result.requires_human_review is True
    assert result.review_reasons == forensic_reasons
    assert result.priority == Priority.P1


@patch("app.services.triage.triage_engine.classify_notice")
def test_forensic_findings_are_preserved_when_gemini_fails(mock_classify):
    mock_classify.side_effect = ConnectionError("API unavailable")

    forensic_reasons = ["SPF authentication failed"]

    result = run_triage(
        "Notice",
        "Legal notice",
        TriageSignals(),
        forensic_authenticity=Authenticity.SUSPECTED_SCAM,
        forensic_review_reasons=forensic_reasons,
    )

    assert result.authenticity == Authenticity.SUSPECTED_SCAM
    assert result.requires_human_review is True
    assert "SPF authentication failed" in result.review_reasons
    assert any(
        "ConnectionError" in reason
        for reason in result.review_reasons
    )
