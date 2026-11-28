"""Safe validation of uploaded document files."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import mimetypes

ALLOWED_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg", ".tif", ".tiff"}
ALLOWED_MIME_TYPES = {
    "application/pdf",
    "image/png",
    "image/jpeg",
    "image/tiff",
}
DEFAULT_MAX_BYTES = 25 * 1024 * 1024


@dataclass(frozen=True)
class FileValidationResult:
    valid: bool
    filename: str
    extension: str
    detected_mime_type: str | None
    size_bytes: int
    errors: tuple[str, ...]


def _detect_file_type(path: Path) -> str | None:
    """Detect type from file signature rather than trusting the extension."""
    try:
        with path.open("rb") as stream:
            header = stream.read(16)
    except OSError:
        return None

    if header.startswith(b"%PDF-"):
        return "application/pdf"
    if header.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if header.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if header.startswith((b"II*\x00", b"MM\x00*")):
        return "image/tiff"
    return None


def validate_file(
    file_path: str | Path,
    *,
    max_bytes: int = DEFAULT_MAX_BYTES,
) -> FileValidationResult:
    path = Path(file_path)
    errors: list[str] = []

    if not path.exists():
        return FileValidationResult(False, path.name, path.suffix.lower(), None, 0,
                                    ("File does not exist.",))
    if not path.is_file():
        return FileValidationResult(False, path.name, path.suffix.lower(), None, 0,
                                    ("Path is not a regular file.",))

    try:
        size = path.stat().st_size
    except OSError as exc:
        return FileValidationResult(False, path.name, path.suffix.lower(), None, 0,
                                    (f"Could not read file metadata: {exc}",))

    extension = path.suffix.lower()
    detected = _detect_file_type(path)

    if size == 0:
        errors.append("File is empty.")
    if size > max_bytes:
        errors.append(f"File exceeds the maximum allowed size of {max_bytes} bytes.")
    if extension not in ALLOWED_EXTENSIONS:
        errors.append(f"Unsupported file extension: {extension or '[none]'}.")
    if detected is None:
        errors.append("File signature is unsupported or unrecognised.")
    elif detected not in ALLOWED_MIME_TYPES:
        errors.append("Detected MIME type is not allowed.")
    else:
        expected = mimetypes.guess_type(path.name)[0]
        # TIFF aliases vary by platform; extension and signature are checked separately.
        if expected and expected != detected and not (
            expected in {"image/tiff", "image/x-tiff"} and detected == "image/tiff"
        ):
            errors.append(
                f"File extension suggests {expected}, but file signature indicates {detected}."
            )

    return FileValidationResult(
        valid=not errors,
        filename=path.name,
        extension=extension,
        detected_mime_type=detected,
        size_bytes=size,
        errors=tuple(errors),
    )
