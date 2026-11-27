
import pytest
from pydantic import ValidationError

from app.schemas.forensic_input import (
    ForensicAnalysisResult,
    AttachmentForensicResult,
    IdentifierResult,
    MonetaryClaim,
)


def make_valid_input():
    return {
        "message_id": "test-message-123",
        "processing_status": "COMPLETED",
        "header_analysis": {
            "spf": "PASS",
            "dkim": "PASS",
            "dmarc": "PASS",
        },
        "email_text": "Please respond to this legal notice.",
        "attachments": [
            {
                "attachment_id": "attachment-1",
                "filename": "notice.pdf",
                "processing_status": "COMPLETED",
                "extracted_text": "Court notice",
                "identifiers": [
                    {
                        "type": "CNR",
                        "value": "ABC123",
                        "verification_status": "VERIFIED",
                        "evidence": "Registry record found",
                    }
                ],
                "dates": [
                    {
                        "value": "2026-12-10",
                        "type": "response_deadline",
                    }
                ],
                "monetary_claims": [
                    {
                        "amount": 50000,
                        "currency": "INR",
                    }
                ],
                "statutory_sections": ["Section 138"],
                "authenticity": {
                    "status": "LIKELY_AUTHENTIC",
                    "reasons": ["Sender domain matches"],
                },
                "triage_signals": {
                    "court_summons_detected": True,
                },
            }
        ],
    }


def test_valid_forensic_input():
    result = ForensicAnalysisResult.model_validate(make_valid_input())

    assert result.message_id == "test-message-123"
    assert len(result.attachments) == 1
    assert result.attachments[0].filename == "notice.pdf"


def test_multiple_attachments_are_supported():
    data = make_valid_input()
    second = make_valid_input()["attachments"][0]
    second["attachment_id"] = "attachment-2"
    second["filename"] = "supporting-document.pdf"

    data["attachments"].append(second)

    result = ForensicAnalysisResult.model_validate(data)

    assert len(result.attachments) == 2


def test_invalid_processing_status_is_rejected():
    data = make_valid_input()
    data["processing_status"] = "UNKNOWN"

    with pytest.raises(ValidationError):
        ForensicAnalysisResult.model_validate(data)


def test_invalid_authenticity_status_is_rejected():
    data = make_valid_input()
    data["attachments"][0]["authenticity"]["status"] = "MAYBE"

    with pytest.raises(ValidationError):
        ForensicAnalysisResult.model_validate(data)


def test_negative_monetary_claim_is_rejected():
    with pytest.raises(ValidationError):
        MonetaryClaim(amount=-500, currency="INR")


def test_invalid_identifier_status_is_rejected():
    with pytest.raises(ValidationError):
        IdentifierResult(
            type="CNR",
            value="ABC123",
            verification_status="MAYBE",
        )


def test_optional_attachment_fields_get_defaults():
    attachment = AttachmentForensicResult(
        attachment_id="attachment-1",
        filename="notice.pdf",
        processing_status="COMPLETED",
    )

    assert attachment.extracted_text == ""
    assert attachment.identifiers == []
    assert attachment.dates == []
    assert attachment.monetary_claims == []
    assert attachment.statutory_sections == []
    assert attachment.warnings == []
