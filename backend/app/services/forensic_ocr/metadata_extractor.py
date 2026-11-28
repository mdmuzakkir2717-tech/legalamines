"""Extract basic PDF/image metadata. Metadata is descriptive, not proof of authenticity."""

from __future__ import annotations

from pathlib import Path
from typing import Any
from datetime import datetime, timezone


def extract_metadata(file_path: str | Path) -> dict[str, Any]:
    path = Path(file_path)
    stat = path.stat()
    result: dict[str, Any] = {
        "filename": path.name,
        "extension": path.suffix.lower(),
        "size_bytes": stat.st_size,
        "modified_at_utc": datetime.fromtimestamp(
            stat.st_mtime, tz=timezone.utc
        ).isoformat(),
    }

    if path.suffix.lower() == ".pdf":
        try:
            import fitz  # PyMuPDF

            with fitz.open(path) as doc:
                result.update({
                    "page_count": doc.page_count,
                    "pdf_metadata": doc.metadata or {},
                    "is_encrypted": bool(doc.is_encrypted),
                })
        except Exception as exc:
            result["metadata_warning"] = f"PDF metadata extraction failed: {exc}"

    return result
