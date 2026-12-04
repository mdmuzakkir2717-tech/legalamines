import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.schemas.forensic_input import ForensicAnalysisResult
from app.schemas.triage_output import Priority, Authenticity
from app.services.triage.forensic_adapter import (
    convert_forensic_result_to_signals,
    extract_identifier_reviews,
    aggregate_forensic_authenticity,
    extract_forensic_review_reasons,
)
from app.services.triage.llm_classifier import GeminiClassification
from app.services.triage.triage_engine import run_triage


def make_forensic_result():
    return ForensicAnalysisResult.model_validate({
        "message_id": "integration-test-001",
        "processing_status": "COMPLETED",
        "header_analysis": {
            "spf": "FAIL",
            "dkim": "PASS",
            "dmarc": "FAIL",
            "reply_to_mismatch": True,
        },
        "attachments": [
            {
                "attachment_id": "attachment-1",
                "filename": "notice.pdf",
                "processing_status": "COMPLETED",
                "authenticity": {
                    "status": "VERIFIED",
                },
                "identifiers": [
                    {
                        "type": "CNR",
                        "value": "ABC123",
                        "verification_status": "VERIFIED",
                        "evidence": "Registry record matched",
                    }
                ],
                "dates": [
                    {
                        "value": "2026-12-10",
                        "type": "response_deadline",
                    }
                ],
                "triage_signals": {
                    "court_summons_detected": True,
                },
            },
            {
                "attachment_id": "attachment-2",
                "filename": "supporting.pdf",
                "processing_status": "COMPLETED",
                "authenticity": {
                    "status": "SUSPECTED_SCAM",
                    "reasons": ["Issuer domain could not be authenticated"],
                },
            },
        ],
    })


@patch("app.services.triage.triage_engine.classify_notice")
def test_forensic_result_flows_through_complete_triage_pipeline(mock_classify):
    mock_classify.return_value = GeminiClassification(
        priority=Priority.P2,
        confidence=0.98,
        authenticity=Authenticity.VERIFIED,
        reasons=["Gemini classified the notice"],
    )

    forensic_result = make_forensic_result()

    # Step 1: Convert forensic findings into deterministic signals.
    signals = convert_forensic_result_to_signals(forensic_result)

    assert signals.court_summons_detected is True

    # Step 2: Extract identifier verification results.
    identifier_reviews = extract_identifier_reviews(forensic_result)

    assert len(identifier_reviews) == 1
    assert identifier_reviews[0].identifier_value == "ABC123"

    # Step 3: Aggregate authenticity across attachments.
    forensic_authenticity = aggregate_forensic_authenticity(
        forensic_result
    )

    assert forensic_authenticity == Authenticity.SUSPECTED_SCAM

    # Step 4: Extract actionable forensic review reasons.
    forensic_review_reasons = extract_forensic_review_reasons(
        forensic_result
    )

    assert "SPF authentication failed" in forensic_review_reasons
    assert "DMARC authentication failed" in forensic_review_reasons
    assert (
        "Sender and Reply-To addresses do not match"
        in forensic_review_reasons
    )

    # Step 5: Run triage using all forensic outputs.
    result = run_triage(
        subject="Legal notice",
        body_text="You are required to respond to this notice.",
        signals=signals,
        identifier_reviews=identifier_reviews,
        forensic_authenticity=forensic_authenticity,
        forensic_review_reasons=forensic_review_reasons,
    )

    # Step 6: Verify the final decision.
    assert result.priority == Priority.P1
    assert result.authenticity == Authenticity.SUSPECTED_SCAM
    assert result.requires_human_review is True
    assert result.identifier_reviews == identifier_reviews

    for reason in forensic_review_reasons:
        assert reason in result.review_reasons