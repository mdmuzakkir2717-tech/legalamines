import hashlib
from pathlib import Path
from fastapi import UploadFile

from app.config import settings


async def save_upload_to_local(organization_id: str, file: UploadFile) -> dict:
    org_dir = Path(settings.upload_dir) / organization_id
    org_dir.mkdir(parents=True, exist_ok=True)

    raw_bytes = await file.read()
    if len(raw_bytes) > settings.max_upload_bytes:
        raise ValueError(f"File exceeds maximum size of {settings.max_upload_bytes} bytes")

    sha256_hash = hashlib.sha256(raw_bytes).hexdigest()
    safe_name = Path(file.filename or "uploaded_file").name
    dest_path = org_dir / f"{sha256_hash[:12]}_{safe_name}"
    dest_path.write_bytes(raw_bytes)

    return {
        "filename": safe_name,
        "mime_type": file.content_type,
        "file_size_bytes": len(raw_bytes),
        "storage_path": str(dest_path),
        "sha256_hash": sha256_hash,
    }