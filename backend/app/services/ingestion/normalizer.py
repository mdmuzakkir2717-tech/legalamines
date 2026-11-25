import hashlib
import json
from datetime import datetime, timezone

from app.schemas.ingested_message import (
    AttachmentInput,
    CanonicalIngestedMessage,
    DirectIngestRequest,
)


def compute_deterministic_key(payload_dict: dict) -> str:
    canonical_str = json.dumps(payload_dict, sort_keys=True, default=str)
    return hashlib.sha256(canonical_str.encode("utf-8")).hexdigest()


def normalize_direct_payload(req: DirectIngestRequest) -> CanonicalIngestedMessage:
    has_headers = bool(req.raw_headers and len(req.raw_headers) > 0)
    key = req.idempotency_key or compute_deterministic_key(
        {
            "org": req.organization_id,
            "channel": "direct_test",
            "sender": req.sender_email,
            "subject": req.subject,
            "body_text": req.body_text,
            "body_html": req.body_html,
            "external_id": req.external_message_id,
        }
    )

    return CanonicalIngestedMessage(
        organization_id=req.organization_id,
        idempotency_key=key,
        external_message_id=req.external_message_id,
        source_channel="direct_test",
        sender_email=req.sender_email,
        reply_to_email=req.reply_to_email,
        subject=req.subject,
        body_text=req.body_text,
        body_html=req.body_html,
        raw_headers=req.raw_headers,
        has_headers=has_headers,
        received_at=req.received_at or datetime.now(timezone.utc),
        attachments=[],
    )


def normalize_uploaded_file(
    organization_id: str,
    file_meta: dict,
    idempotency_key: str | None = None,
    sender_email: str | None = None,
    subject: str | None = None,
    body_text: str | None = None,
) -> CanonicalIngestedMessage:
    key = idempotency_key or compute_deterministic_key(
        {
            "org": organization_id,
            "channel": "file_upload",
            "sha256": file_meta["sha256_hash"],
            "filename": file_meta["filename"],
        }
    )

    return CanonicalIngestedMessage(
        organization_id=organization_id,
        idempotency_key=key,
        external_message_id=None,
        source_channel="file_upload",
        sender_email=sender_email,
        reply_to_email=None,
        subject=subject or file_meta["filename"],
        body_text=body_text,
        body_html=None,
        raw_headers=None,
        has_headers=False,
        received_at=datetime.now(timezone.utc),
        attachments=[AttachmentInput(**file_meta)],
    )