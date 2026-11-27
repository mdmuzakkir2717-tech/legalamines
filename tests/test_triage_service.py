import sys
from pathlib import Path
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.schemas.forensic_input import ForensicAnalysisResult
from app.schemas.triage_output import (
    TriageOutput,
    Priority,
    Authenticity,
)
from app.services.triage.llm_classifier import GeminiClassification
from app.services.triage.triage_service import (
    run_triage_from_forensic_result,
)


def make_forensic_result():
    return ForensicAnalysisResult.model_validate({
        "message_id": "service-test-001",
        "processing_status": "COMPLETED",
        "email_text": "You are required to respond to this legal notice.",
        "header_analysis": {
            "spf": "PASS",
            "dkim": "PASS",
            "dmarc": "PASS",
        },
        "attachments": [
            {
                "attachment_id": "attachment-1",
                "filename": "notice.pdf",
                "processing_status": "COMPLETED",
                "authenticity": {
                    "status": "LIKELY_AUTHENTIC",
                },
                "identifiers": [
                    {
                        "type": "CNR",
                        "value": "ABC123",
                        "verification_status": "VERIFIED",
                        "evidence": "Registry record matched",
                    }
                ],
                "triage_signals": {
                    "court_summons_detected": True,
                },
            }
        ],
    })


def mock_gemini_result():
    return GeminiClassification(
        priority=Priority.P1,
        confidence=0.98,
        authenticity=Authenticity.LIKELY_AUTHENTIC,
        reasons=["Notice classified successfully"],
    )


@patch("app.services.triage.triage_engine.classify_notice")
def test_valid_forensic_input_returns_triage_output(mock_classify):
    mock_classify.return_value = mock_gemini_result()

    result = run_triage_from_forensic_result(
        subject="Legal notice",
        forensic_result=make_forensic_result(),
    )

    assert isinstance(result, TriageOutput)
    assert result.priority == Priority.P1
    assert result.authenticity == Authenticity.LIKELY_AUTHENTIC


@patch("app.services.triage.triage_engine.classify_notice")
def test_subject_and_email_text_reach_gemini(mock_classify):
    mock_classify.return_value = mock_gemini_result()

    run_triage_from_forensic_result(
        subject="Important legal notice",
        forensic_result=make_forensic_result(),
    )

    mock_classify.assert_called_once_with(
        "Important legal notice",
        "You are required to respond to this legal notice.",
    )


def test_invalid_forensic_input_is_rejected():
    with pytest.raises(TypeError):
        run_triage_from_forensic_result(
            subject="Legal notice",
            forensic_result={"message_id": "invalid"},
        )


def test_empty_subject_is_rejected():
    with pytest.raises(ValueError, match="subject"):
        run_triage_from_forensic_result(
            subject="   ",
            forensic_result=make_forensic_result(),
        )


def test_mixed_currency_claims_are_rejected_with_threshold():
    data = make_forensic_result().model_dump()

    data["attachments"][0]["monetary_claims"] = [
        {
            "amount": 50000,
            "currency": "INR",
        },
        {
            "amount": 1000,
            "currency": "USD",
        },
    ]

    forensic_result = ForensicAnalysisResult.model_validate(data)

    with pytest.raises(ValueError, match="different currencies"):
        run_triage_from_forensic_result(
            subject="Legal notice",
            forensic_result=forensic_result,
            company_claim_threshold=40000,
        )


@patch("app.services.triage.triage_engine.classify_notice")
def test_forensic_review_findings_reach_final_output(mock_classify):
    mock_classify.return_value = mock_gemini_result()

    data = make_forensic_result().model_dump()
    data["header_analysis"]["spf"] = "FAIL"

    forensic_result = ForensicAnalysisResult.model_validate(data)

    result = run_triage_from_forensic_result(
        subject="Legal notice",
        forensic_result=forensic_result,
    )

    assert result.requires_human_review is True
    assert "SPF authentication failed" in result.review_reasons


@patch("app.services.triage.triage_engine.classify_notice")
def test_forensic_suspected_scam_reaches_final_output(mock_classify):
    mock_classify.return_value = mock_gemini_result()

    data = make_forensic_result().model_dump()
    data["attachments"][0]["authenticity"] = {
        "status": "SUSPECTED_SCAM",
        "reasons": ["Issuer domain is suspicious"],
    }

    forensic_result = ForensicAnalysisResult.model_validate(data)

    result = run_triage_from_forensic_result(
        subject="Legal notice",
        forensic_result=forensic_result,
    )

    assert result.authenticity == Authenticity.SUSPECTED_SCAM
    assert result.requires_human_review is True
    assert "Issuer domain is suspicious" in result.review_reasons
@patch("app.services.triage.triage_engine.classify_notice")
def test_failed_forensic_processing_skips_gemini(mock_classify):
    data = make_forensic_result().model_dump()
    data["processing_status"] = "FAILED"

    forensic_result = ForensicAnalysisResult.model_validate(data)

    result = run_triage_from_forensic_result(
        subject="Legal notice",
        forensic_result=forensic_result,
    )

    mock_classify.assert_not_called()

    assert result.priority == Priority.P1
    assert result.confidence == 0.0
    assert result.authenticity == Authenticity.UNVERIFIED
    assert result.requires_human_review is True
    assert any(
        "failed" in reason.lower()
        for reason in result.review_reasons
    )


@patch("app.services.triage.triage_engine.classify_notice")
def test_partial_forensic_processing_runs_gemini_but_requires_review(
    mock_classify,
):
    mock_classify.return_value = mock_gemini_result()

    data = make_forensic_result().model_dump()
    data["processing_status"] = "PARTIAL"

    forensic_result = ForensicAnalysisResult.model_validate(data)

    result = run_triage_from_forensic_result(
        subject="Legal notice",
        forensic_result=forensic_result,
    )

    mock_classify.assert_called_once()

    assert result.requires_human_review is True
    assert any(
        "partial" in reason.lower()
        for reason in result.review_reasons
    )