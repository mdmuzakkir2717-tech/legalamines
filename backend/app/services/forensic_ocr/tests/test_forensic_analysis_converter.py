import pytest

from app.schemas.forensic_input import (
    AttachmentForensicResult,
    ForensicAnalysisResult,
)
from app.services.forensic_ocr.schemas import HeaderAnalysis
from app.services.forensic_ocr.forensic_analysis_converter import (
    convert_to_triage_input,
)


def make_attachment(
    attachment_id="attachment-123",
    status="COMPLETED",
):
    return AttachmentForensicResult(
        attachment_id=attachment_id,
        filename="notice.pdf",
        processing_status=status,
        extracted_text="Legal notice text.",
    )


def test_builds_expected_triage_input():
    result = convert_to_triage_input(
        message_id="message-123",
        email_text="Please review the attached notice.",
        attachments=[make_attachment()],
    )

    assert isinstance(result, ForensicAnalysisResult)
    assert result.message_id == "message-123"
    assert result.email_text == "Please review the attached notice."
    assert len(result.attachments) == 1
    assert result.attachments[0].attachment_id == "attachment-123"


def test_preserves_multiple_attachments():
    attachments = [
        make_attachment("attachment-1"),
        make_attachment("attachment-2"),
    ]

    result = convert_to_triage_input(
        message_id="message-123",
        email_text="Email body.",
        attachments=attachments,
    )

    assert len(result.attachments) == 2
    assert result.attachments[0].attachment_id == "attachment-1"
    assert result.attachments[1].attachment_id == "attachment-2"


def test_all_completed_attachments_produce_completed_status():
    result = convert_to_triage_input(
        message_id="message-123",
        email_text="Email body.",
        attachments=[
            make_attachment(status="COMPLETED"),
            make_attachment("attachment-2", "COMPLETED"),
        ],
    )

    assert result.processing_status == "COMPLETED"


def test_mixed_attachment_statuses_produce_partial_status():
    result = convert_to_triage_input(
        message_id="message-123",
        email_text="Email body.",
        attachments=[
            make_attachment(status="COMPLETED"),
            make_attachment("attachment-2", "FAILED"),
        ],
    )

    assert result.processing_status == "PARTIAL"


def test_all_failed_attachments_produce_failed_status():
    result = convert_to_triage_input(
        message_id="message-123",
        email_text="Email body.",
        attachments=[
            make_attachment(status="FAILED"),
            make_attachment("attachment-2", "FAILED"),
        ],
    )

    assert result.processing_status == "FAILED"


def test_email_without_attachments_can_be_completed():
    result = convert_to_triage_input(
        message_id="message-123",
        email_text="This is an email without attachments.",
        attachments=[],
    )

    assert result.processing_status == "COMPLETED"
    assert result.attachments == []


def test_empty_email_without_attachments_is_partial():
    result = convert_to_triage_input(
        message_id="message-123",
        email_text="",
        attachments=[],
    )

    assert result.processing_status == "PARTIAL"


def test_header_statuses_are_normalized():
    result = convert_to_triage_input(
        message_id="message-123",
        email_text="Email body.",
        attachments=[],
        ocr_header_analysis=HeaderAnalysis(
            spf="PASS",
            dkim="SOFTFAIL",
            dmarc="FAIL",
            sender_domain="example.com",
            reply_to_mismatch=True,
        ),
    )

    assert result.header_analysis.spf == "PASS"
    assert result.header_analysis.dkim == "UNKNOWN"
    assert result.header_analysis.dmarc == "FAIL"
    assert result.header_analysis.sender_domain == "example.com"
    assert result.header_analysis.reply_to_mismatch is True


def test_header_defaults_when_no_header_data_is_available():
    result = convert_to_triage_input(
        message_id="message-123",
        email_text="Email body.",
        attachments=[],
    )

    assert result.header_analysis.spf == "UNKNOWN"
    assert result.header_analysis.dkim == "UNKNOWN"
    assert result.header_analysis.dmarc == "UNKNOWN"


def test_message_warnings_are_preserved():
    result = convert_to_triage_input(
        message_id="message-123",
        email_text="Email body.",
        attachments=[],
        warnings=["Header analysis was unavailable."],
    )

    assert result.warnings == ["Header analysis was unavailable."]


def test_empty_message_id_is_rejected():
    with pytest.raises(ValueError):
        convert_to_triage_input(
            message_id="",
            email_text="Email body.",
            attachments=[],
        )


def test_non_string_email_text_is_rejected():
    with pytest.raises(TypeError):
        convert_to_triage_input(
            message_id="message-123",
            email_text=None,
            attachments=[],
        )