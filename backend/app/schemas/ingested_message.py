from datetime import datetime
from typing import Any
from uuid import UUID
from pydantic import BaseModel, Field


class AttachmentInput(BaseModel):
    filename: str
    mime_type: str | None = None
    file_size_bytes: int
    storage_path: str
    sha256_hash: str


class DirectIngestRequest(BaseModel):
    organization_id: str = Field(default="default_org", min_length=1)
    idempotency_key: str | None = None
    external_message_id: str | None = None
    sender_email: str | None = None
    reply_to_email: str | None = None
    subject: str | None = None
    body_text: str | None = None
    body_html: str | None = None
    raw_headers: dict[str, Any] | None = None
    received_at: datetime | None = None


class CanonicalIngestedMessage(BaseModel):
    organization_id: str
    idempotency_key: str
    external_message_id: str | None = None
    source_channel: str
    sender_email: str | None = None
    reply_to_email: str | None = None
    subject: str | None = None
    body_text: str | None = None
    body_html: str | None = None
    raw_headers: dict[str, Any] | None = None
    has_headers: bool = False
    received_at: datetime | None = None
    attachments: list[AttachmentInput] = Field(default_factory=list)


class IngestResponse(BaseModel):
    ingested_message_id: UUID
    organization_id: str
    idempotency_key: str
    status: str
    duplicate: bool
    has_headers: bool