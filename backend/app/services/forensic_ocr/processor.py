"""Orchestrates forensics, OCR, identification, and triage JSON generation."""

from __future__ import annotations

from pathlib import Path
from uuid import UUID
import logging

from .file_validator import validate_file
from .metadata_extractor import extract_metadata
from .hash_generator import calculate_sha256
from .ocr_engine import extract_document_text
from .text_cleaner import clean_text
from .identifier_extractor import extract_identifiers
from .registry_verifier import RegistryVerifier
from .date_extractor import extract_dates
from .monetary_extractor import extract_monetary_claims
from .statutory_extractor import extract_statutory_sections
from .header_forensic import analyse_headers
from .authenticity_assessor import assess_authenticity
from .schemas import ForensicOutput

logger = logging.getLogger(__name__)


class ForensicProcessor:
    def __init__(
        self,
        *,
        registry_verifier: RegistryVerifier | None = None,
        ocr_language: str = "eng",
        max_file_bytes: int = 25 * 1024 * 1024,
    ):
        self.registry_verifier = registry_verifier or RegistryVerifier()
        self.ocr_language = ocr_language
        self.max_file_bytes = max_file_bytes

    def process(
        self,
        file_path: str | Path,
        message_id: str,
        header_data: dict | None = None,
    ) -> ForensicOutput:
        # Validate the UUID so the response preserves the agreed message identifier.
        try:
            message_id = str(UUID(str(message_id)))
        except (ValueError, TypeError, AttributeError) as exc:
            raise ValueError("message_id must be a valid UUID") from exc

        warnings: list[str] = []
        validation = validate_file(file_path, max_bytes=self.max_file_bytes)

        if not validation.valid:
            warnings.extend(validation.errors)
            header = analyse_headers(header_data)
            authenticity = assess_authenticity(
                file_valid=False,
                header_analysis=header,
                identifiers=[],
                warnings=warnings,
            )
            return ForensicOutput(
                message_id=message_id,
                processing_status="FAILED",
                header_analysis=header,
                extracted_text="",
                identifiers=[],
                dates=[],
                monetary_claims=[],
                statutory_sections=[],
                authenticity=authenticity,
                warnings=warnings,
            )

        # Preserve forensic details in logs/internal processing. The current triage
        # contract does not include hash or metadata fields.
        try:
            metadata = extract_metadata(file_path)
            file_hash = calculate_sha256(file_path)
            logger.info(
                "Document metadata extracted",
                extra={
                    "message_id": message_id,
                    "sha256": file_hash,
                    "metadata": metadata,
                },
            )
        except Exception as exc:
            warnings.append(f"Forensic metadata/hash extraction failed: {type(exc).__name__}")

        try:
            ocr_result = extract_document_text(
                file_path, language=self.ocr_language
            )
            warnings.extend(ocr_result.warnings)
            extracted_text = clean_text(ocr_result.text)
        except Exception as exc:
            logger.exception("Text extraction failed for message %s", message_id)
            warnings.append(f"Text extraction failed: {type(exc).__name__}")
            extracted_text = ""

        identifiers = extract_identifiers(extracted_text)
        identifiers = self.registry_verifier.verify_many(identifiers)
        dates = extract_dates(extracted_text)
        monetary_claims = extract_monetary_claims(extracted_text)
        statutory_sections = extract_statutory_sections(extracted_text)
        header = analyse_headers(header_data)

        if not extracted_text:
            warnings.append("No text could be extracted from the document.")

        authenticity = assess_authenticity(
            file_valid=True,
            header_analysis=header,
            identifiers=identifiers,
            warnings=warnings,
        )

        status = "COMPLETED" if extracted_text else "PARTIAL"

        return ForensicOutput(
            message_id=message_id,
            processing_status=status,
            header_analysis=header,
            extracted_text=extracted_text,
            identifiers=identifiers,
            dates=dates,
            monetary_claims=monetary_claims,
            statutory_sections=statutory_sections,
            authenticity=authenticity,
            warnings=warnings,
        )


def process_document(
    file_path: str | Path,
    message_id: str,
    header_data: dict | None = None,
) -> dict:
    """Convenience function returning a JSON-serialisable dictionary."""
    return ForensicProcessor().process(
        file_path, message_id, header_data
    ).model_dump()
