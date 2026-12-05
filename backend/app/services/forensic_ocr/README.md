# LegalAmines forensic_ocr module

This package implements a baseline document forensics, OCR, and structured
identification pipeline. It returns the triage JSON contract supplied by the
project team.

## Install

```bash
pip install -r requirements.txt
```

For scanned PDFs and image OCR, install the Tesseract OCR application on the
machine and ensure its executable is available on PATH. Native text PDFs can
be processed with PyMuPDF without Tesseract.

## Usage

```python
from forensic_ocr.processor import ForensicProcessor

processor = ForensicProcessor()
result = processor.process(
    file_path="sample_notice.pdf",
    message_id="550e8400-e29b-41d4-a716-446655440000",
    header_data={
        "spf": "PASS",
        "dkim": "PASS",
        "dmarc": "PASS",
        "sender_domain": "example.com",
        "reply_to_mismatch": False,
    },
)
print(result.model_dump())
```

## Important integration notes

- `header_data` must be supplied by trusted ingestion/mail infrastructure.
  This package does not validate raw SPF, DKIM, or DMARC itself.
- Identifier extraction is not identifier verification. The default registry
  adapter returns `UNVERIFIED`. Connect an authorised registry provider before
  returning `VERIFIED`.
- PDF metadata and SHA-256 are currently logged internally because the agreed
  triage JSON does not contain fields for them. Ask the triage team before
  extending the response schema.
- The authenticity assessor is intentionally conservative. File validity,
  email authentication, and registry matches are separate signals; none alone
  proves that the legal content is genuine.
- Regex-based date, amount, identifier, and statutory extraction is a baseline.
  It requires representative test documents and human review before production.
- Treat documents as untrusted input. Store originals securely, restrict file
  access, set upload limits, and avoid logging extracted legal text or sensitive
  personal data.
