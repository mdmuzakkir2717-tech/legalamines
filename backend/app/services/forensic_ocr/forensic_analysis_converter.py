"""Build the complete triage input from converted OCR attachment results."""

from __future__ import annotations

from collections.abc import Sequence

from app.schemas.forensic_input import (
    AttachmentForensicResult,
    ForensicAnalysisResult,
    HeaderAnalysis as TriageHeaderAnalysis,
)
from app.services.forensic_ocr.schemas import (
    HeaderAnalysis as OCRHeaderAnalysis,
)


# The triage schema accepts only PASS, FAIL, NONE, and UNKNOWN.
# More specific or ambiguous authentication results are mapped
# conservatively rather than being treated as a definitive failure.
HEADER_STATUS_MAP = {
    "PASS": "PASS",
    "FAIL": "FAIL",
    "NONE": "NONE",
    "UNKNOWN": "UNKNOWN",
    "NEUTRAL": "UNKNOWN",
    "SOFTFAIL": "UNKNOWN",
    "TEMPERROR": "UNKNOWN",
    "PERMERROR": "UNKNOWN",
}


def normalize_header_status(value: str | None) -> str:
    """Convert an OCR header status to a status accepted by triage."""

    if not value:
        return "UNKNOWN"

    return HEADER_STATUS_MAP.get(value.strip().upper(), "UNKNOWN")


def convert_header_analysis(
    header: OCRHeaderAnalysis | None,
) -> TriageHeaderAnalysis:
    """
    Convert the header fields available from the OCR module.

    Sender email, reply-to address, and lookalike-domain analysis
    are not inferred because they are not present in OCRHeaderAnalysis.
    """

    if header is None:
        return TriageHeaderAnalysis()

    return TriageHeaderAnalysis(
        sender_domain=header.sender_domain or None,
        spf=normalize_header_status(header.spf),
        dkim=normalize_header_status(header.dkim),
        dmarc=normalize_header_status(header.dmarc),
        reply_to_mismatch=header.reply_to_mismatch,
    )


def determine_processing_status(
    attachments: Sequence[AttachmentForensicResult],
    email_text: str,
) -> str:
    """Determine the overall message processing status."""

    if not attachments:
        return "COMPLETED" if email_text.strip() else "PARTIAL"

    statuses = [attachment.processing_status for attachment in attachments]

    if all(status == "FAILED" for status in statuses):
        return "FAILED"

    if all(status == "COMPLETED" for status in statuses):
        return "COMPLETED"

    # A mixture of completed, partial, or failed attachments
    # means the overall message was only partially processed.
    return "PARTIAL"


def convert_to_triage_input(
    *,
    message_id: str,
    email_text: str,
    attachments: Sequence[AttachmentForensicResult],
    ocr_header_analysis: OCRHeaderAnalysis | None = None,
    warnings: Sequence[str] | None = None,
) -> ForensicAnalysisResult:
    """
    Assemble the complete ForensicAnalysisResult expected by triage.

    Attachment IDs and filenames must already have been assigned by
    the caller and preserved in the attachment results.
    """

    if not message_id or not message_id.strip():
        raise ValueError("message_id cannot be empty")

    if not isinstance(email_text, str):
        raise TypeError("email_text must be a string")

    attachment_list = list(attachments)

    return ForensicAnalysisResult(
        message_id=message_id,
        processing_status=determine_processing_status(
            attachment_list,
            email_text,
        ),
        header_analysis=convert_header_analysis(ocr_header_analysis),
        email_text=email_text,
        attachments=attachment_list,
        warnings=list(warnings or []),
    )