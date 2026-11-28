from app.services.forensic_ocr.identifier_extractor import extract_identifiers
from app.services.forensic_ocr.date_extractor import extract_dates
from app.services.forensic_ocr.monetary_extractor import extract_monetary_claims
from app.services.forensic_ocr.statutory_extractor import extract_statutory_sections
from app.services.forensic_ocr.header_forensic import analyse_headers


def test_identifier_extraction_is_unverified_by_default():
    result = extract_identifiers("CNR ABCD012345678901 and PAN ABCDE1234F")
    assert result
    assert all(x["verification_status"] == "UNVERIFIED" for x in result)


def test_extract_iso_date():
    assert {"value": "2026-12-10", "type": "response_deadline"} in extract_dates(
        "You must respond by 2026-12-10."
    )


def test_extract_inr_amount():
    assert {"amount": 50000, "currency": "INR"} in extract_monetary_claims(
        "The outstanding amount is INR 50,000."
    )


def test_extract_statutory_reference():
    values = extract_statutory_sections(
        "Proceedings under Section 138 of the Negotiable Instruments Act."
    )
    assert values


def test_header_defaults_unknown():
    result = analyse_headers({})
    assert result["spf"] == "UNKNOWN"
    assert result["dmarc"] == "UNKNOWN"
