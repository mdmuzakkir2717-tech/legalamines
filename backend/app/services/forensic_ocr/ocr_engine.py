"""Text extraction from text PDFs and scanned PDFs/images.

PyMuPDF is used for PDFs. pytesseract is an optional OCR dependency for scanned
pages/images; install the Tesseract application separately on the host.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import fitz
from PIL import Image
import io


@dataclass
class OCRResult:
    text: str
    engine: str
    page_count: int
    average_confidence: float | None
    warnings: list[str]


def _tesseract_image(image: Image.Image, language: str) -> tuple[str, float | None]:
    try:
        import pytesseract
        from pytesseract import Output
    except ImportError as exc:
        raise RuntimeError(
            "Scanned document detected, but pytesseract is not installed. "
            "Install pytesseract and the Tesseract OCR system package."
        ) from exc

    data: dict[str, Any] = pytesseract.image_to_data(
        image, lang=language, output_type=Output.DICT
    )
    words: list[str] = []
    confidences: list[float] = []
    for word, raw_conf in zip(data.get("text", []), data.get("conf", [])):
        word = (word or "").strip()
        try:
            confidence = float(raw_conf)
        except (TypeError, ValueError):
            confidence = -1
        if word:
            words.append(word)
            if confidence >= 0:
                confidences.append(confidence / 100.0)

    text = pytesseract.image_to_string(image, lang=language)
    average = sum(confidences) / len(confidences) if confidences else None
    return text, average


def extract_document_text(
    file_path: str | Path,
    *,
    language: str = "eng",
    min_native_chars_per_page: int = 20,
    dpi: int = 220,
) -> OCRResult:
    path = Path(file_path)
    suffix = path.suffix.lower()
    warnings: list[str] = []
    page_confidences: list[float] = []

    if suffix == ".pdf":
        page_texts: list[str] = []
        with fitz.open(path) as doc:
            for page_number, page in enumerate(doc, start=1):
                native_text = page.get_text("text").strip()
                if len(native_text) >= min_native_chars_per_page:
                    page_texts.append(native_text)
                    continue

                pix = page.get_pixmap(dpi=dpi, alpha=False)
                image = Image.open(io.BytesIO(pix.tobytes("png"))).convert("RGB")
                try:
                    ocr_text, confidence = _tesseract_image(image, language)
                    page_texts.append(ocr_text)
                    if confidence is not None:
                        page_confidences.append(confidence)
                except RuntimeError as exc:
                    warnings.append(f"Page {page_number}: {exc}")
                    page_texts.append(native_text)

        engine = "pymupdf+tesseract" if page_confidences else "pymupdf"
        average = (
            sum(page_confidences) / len(page_confidences)
            if page_confidences else None
        )
        return OCRResult(
            text="\n\n".join(page_texts),
            engine=engine,
            page_count=len(page_texts),
            average_confidence=average,
            warnings=warnings,
        )

    if suffix in {".png", ".jpg", ".jpeg", ".tif", ".tiff"}:
        with Image.open(path) as image:
            text, confidence = _tesseract_image(image.convert("RGB"), language)
        return OCRResult(
            text=text,
            engine="tesseract",
            page_count=1,
            average_confidence=confidence,
            warnings=warnings,
        )

    raise ValueError(f"Unsupported document extension: {suffix}")
