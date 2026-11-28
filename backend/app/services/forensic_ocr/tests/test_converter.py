
import pytest

from app.schemas.forensic_input import AttachmentForensicResult
from app.services.forensic_ocr.schemas import (
    ForensicOutput,
    HeaderAnalysis,
    Authenticity,
    Identifier,
)
from app.services.forensic_ocr.forensic_converter import (
    convert_forensic_output_to_attachment,
)


def make_output(
    authenticity_status="UNVERIFIED",
    identifier_status="UNVERIFIED",
):
    return ForensicOutput(
        message_id="12345678-1234-5678-1234-567812345678",
        processing_status="COMPLETED",
        header_analysis=HeaderAnalysis(),
        extracted_text="Legal notice issued under Section 138.",
        identifiers=[
            Identifier(
                type="CIN",
                value="U12345KA2020PTC123456",
                verification_status=identifier_status,
                evidence="Extracted from document.",
            )
        ],
        dates=[],
        monetary_claims=[],
        statutory_sections=["Section 138"],
        authenticity=Authenticity(
            status=authenticity_status,
            reasons=["Registry verification unavailable."],
        ),
        warnings=[],
    )


def test_converter_preserves_attachment_identity():
    result = convert_forensic_output_to_attachment(
        attachment_id="attachment-123",
        filename="notice.pdf",
        forensic_output=make_output(),
    )

    assert result.attachment_id == "attachment-123"
    assert result.filename == "notice.pdf"


def test_converter_produces_expected_schema():
    result = convert_forensic_output_to_attachment(
        attachment_id="attachment-123",
        filename="notice.pdf",
        forensic_output=make_output(),
    )

    assert isinstance(result, AttachmentForensicResult)
    assert result.processing_status == "COMPLETED"
    assert result.extracted_text.startswith("Legal notice")
    assert result.statutory_sections == ["Section 138"]


def test_invalid_identifier_becomes_unverified():
    result = convert_forensic_output_to_attachment(
        attachment_id="attachment-123",
        filename="notice.pdf",
        forensic_output=make_output(identifier_status="INVALID"),
    )

    identifier = result.identifiers[0]

    assert identifier.verification_status == "UNVERIFIED"
    assert "invalid" in identifier.evidence.lower()


def test_suspicious_authenticity_does_not_become_scam():
    result = convert_forensic_output_to_attachment(
        attachment_id="attachment-123",
        filename="notice.pdf",
        forensic_output=make_output(
            authenticity_status="SUSPICIOUS"
        ),
    )

    assert result.authenticity.status == "UNVERIFIED"


def test_failed_authenticity_becomes_unverified():
    result = convert_forensic_output_to_attachment(
        attachment_id="attachment-123",
        filename="notice.pdf",
        forensic_output=make_output(
            authenticity_status="FAILED"
        ),
    )

    assert result.authenticity.status == "UNVERIFIED"


@pytest.mark.parametrize("field,value", [
    ("attachment_id", ""),
    ("filename", ""),
])
def test_empty_attachment_metadata_is_rejected(field, value):
    kwargs = {
        "attachment_id": "attachment-123",
        "filename": "notice.pdf",
        "forensic_output": make_output(),
    }
    kwargs[field] = value

    with pytest.raises(ValueError):
        convert_forensic_output_to_attachment(**kwargs)
