from datetime import date

import pytest

from app.schemas.forensic_input import ForensicAnalysisResult
from app.schemas.triage_output import Authenticity
from app.services.triage.forensic_adapter import (
    aggregate_forensic_authenticity,
    convert_forensic_result_to_signals,
    extract_forensic_review_reasons,
    extract_identifier_reviews,
)


def make_forensic_result():
    return ForensicAnalysisResult.model_validate({
        "message_id": "test-message-123",
        "processing_status": "COMPLETED",
        "attachments": [
            {
                "attachment_id": "attachment-1",
                "filename": "notice.pdf",
                "processing_status": "COMPLETED",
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
                "identifiers": [
                    {
                        "type": "CNR",
                        "value": "ABC123",
                        "verification_status": "UNVERIFIED",
                        "evidence": "Registry lookup unavailable",
                    }
                ],
                "triage_signals": {
                    "court_summons_detected": True,
                },
            }
        ],
    })


def test_converts_deadline():
    signals = convert_forensic_result_to_signals(make_forensic_result())
    assert signals.deadline_date == date(2026, 12, 10)


def test_converts_claim_amount():
    signals = convert_forensic_result_to_signals(
        make_forensic_result(),
        company_claim_threshold=40000,
    )
    assert signals.claim_amount == 50000
    assert signals.company_claim_threshold == 40000


def test_converts_court_summons_signal():
    signals = convert_forensic_result_to_signals(make_forensic_result())
    assert signals.court_summons_detected is True


def test_aggregates_multiple_attachments():
    data = make_forensic_result().model_dump()
    data["attachments"].append({
        "attachment_id": "attachment-2",
        "filename": "supporting.pdf",
        "processing_status": "COMPLETED",
        "triage_signals": {
            "regulatory_notice_detected": True,
            "statutory_demand_detected": True,
        },
    })

    result = ForensicAnalysisResult.model_validate(data)
    signals = convert_forensic_result_to_signals(result)

    assert signals.court_summons_detected is True
    assert signals.regulatory_notice_detected is True
    assert signals.statutory_demand_detected is True


def test_uses_earliest_deadline():
    data = make_forensic_result().model_dump()
    data["attachments"].append({
        "attachment_id": "attachment-2",
        "filename": "second.pdf",
        "processing_status": "COMPLETED",
        "dates": [{
            "value": "2026-12-05",
            "type": "response_deadline",
        }],
    })

    result = ForensicAnalysisResult.model_validate(data)
    signals = convert_forensic_result_to_signals(result)

    assert signals.deadline_date == date(2026, 12, 5)


def test_mixed_currencies_are_rejected_with_threshold():
    data = make_forensic_result().model_dump()
    data["attachments"][0]["monetary_claims"].append({
        "amount": 1000,
        "currency": "USD",
    })

    result = ForensicAnalysisResult.model_validate(data)

    with pytest.raises(ValueError):
        convert_forensic_result_to_signals(
            result,
            company_claim_threshold=40000,
        )


def test_missing_deadline_returns_none():
    data = make_forensic_result().model_dump()
    data["attachments"][0]["dates"] = []

    result = ForensicAnalysisResult.model_validate(data)
    signals = convert_forensic_result_to_signals(result)

    assert signals.deadline_date is None


def test_extracts_identifier_review():
    reviews = extract_identifier_reviews(make_forensic_result())

    assert len(reviews) == 1
    assert reviews[0].identifier_type == "CNR"
    assert reviews[0].identifier_value == "ABC123"
    assert reviews[0].verification_status == "UNVERIFIED"
    assert reviews[0].evidence == "Registry lookup unavailable"


def test_extracts_identifiers_from_multiple_attachments():
    data = make_forensic_result().model_dump()
    data["attachments"].append({
        "attachment_id": "attachment-2",
        "filename": "second.pdf",
        "processing_status": "COMPLETED",
        "identifiers": [
            {
                "type": "GSTIN",
                "value": "GST123",
                "verification_status": "NOT_FOUND",
            },
            {
                "type": "DIN",
                "value": "DIN123",
                "verification_status": "VERIFIED",
            },
        ],
    })

    result = ForensicAnalysisResult.model_validate(data)
    reviews = extract_identifier_reviews(result)

    assert len(reviews) == 3
    assert [item.identifier_type for item in reviews] == [
        "CNR", "GSTIN", "DIN"
    ]
    assert [item.verification_status for item in reviews] == [
        "UNVERIFIED", "NOT_FOUND", "VERIFIED"
    ]


def test_no_identifiers_returns_empty_list():
    data = make_forensic_result().model_dump()
    data["attachments"][0]["identifiers"] = []

    result = ForensicAnalysisResult.model_validate(data)

    assert extract_identifier_reviews(result) == []


def test_aggregate_authenticity_returns_most_concerning_status():
    data = make_forensic_result().model_dump()
    data["attachments"][0]["authenticity"]["status"] = "VERIFIED"
    data["attachments"].append({
        "attachment_id": "attachment-2",
        "filename": "suspicious.pdf",
        "processing_status": "COMPLETED",
        "authenticity": {
            "status": "SUSPECTED_SCAM",
        },
    })

    result = ForensicAnalysisResult.model_validate(data)

    assert aggregate_forensic_authenticity(result) == Authenticity.SUSPECTED_SCAM


def test_aggregate_authenticity_returns_none_without_attachments():
    data = make_forensic_result().model_dump()
    data["attachments"] = []

    result = ForensicAnalysisResult.model_validate(data)

    assert aggregate_forensic_authenticity(result) is None


def test_likely_authentic_attachment_does_not_create_review_reason():
    data = make_forensic_result().model_dump()
    data["attachments"][0]["authenticity"] = {
        "status": "LIKELY_AUTHENTIC",
        "reasons": ["Document layout appears consistent"],
    }

    result = ForensicAnalysisResult.model_validate(data)

    assert extract_forensic_review_reasons(result) == []


def test_unverified_authenticity_creates_review_reason():
    data = make_forensic_result().model_dump()
    data["attachments"][0]["authenticity"] = {
        "status": "UNVERIFIED",
        "reasons": ["Issuer could not be confirmed"],
    }

    result = ForensicAnalysisResult.model_validate(data)
    reasons = extract_forensic_review_reasons(result)

    assert any("could not be verified" in reason for reason in reasons)
    assert "Issuer could not be confirmed" in reasons


def test_suspected_scam_creates_review_reason():
    data = make_forensic_result().model_dump()
    data["attachments"][0]["authenticity"] = {
        "status": "SUSPECTED_SCAM",
        "reasons": ["Issuer domain is suspicious"],
    }

    result = ForensicAnalysisResult.model_validate(data)
    reasons = extract_forensic_review_reasons(result)

    assert any("suspected scam" in reason for reason in reasons)
    assert "Issuer domain is suspicious" in reasons


def test_header_failures_create_review_reasons():
    data = make_forensic_result().model_dump()
    data["header_analysis"] = {
        "spf": "FAIL",
        "dkim": "FAIL",
        "dmarc": "FAIL",
        "reply_to_mismatch": True,
        "lookalike_domain": True,
    }

    result = ForensicAnalysisResult.model_validate(data)
    reasons = extract_forensic_review_reasons(result)

    assert "SPF authentication failed" in reasons
    assert "DKIM authentication failed" in reasons
    assert "DMARC authentication failed" in reasons
    assert "Sender and Reply-To addresses do not match" in reasons
    assert "Potential lookalike or impersonation domain detected" in reasons


def test_partial_processing_creates_review_reasons():
    data = make_forensic_result().model_dump()
    data["processing_status"] = "PARTIAL"
    data["attachments"][0]["processing_status"] = "FAILED"

    result = ForensicAnalysisResult.model_validate(data)
    reasons = extract_forensic_review_reasons(result)

    assert "Forensic processing status: PARTIAL" in reasons
    assert "Attachment notice.pdf processing status: FAILED" in reasons


def test_review_reasons_are_deduplicated():
    data = make_forensic_result().model_dump()
    data["attachments"][0]["authenticity"] = {
        "status": "UNVERIFIED",
        "reasons": ["Issuer could not be confirmed"] * 2,
    }

    result = ForensicAnalysisResult.model_validate(data)
    reasons = extract_forensic_review_reasons(result)

    assert len(reasons) == len(set(reasons))