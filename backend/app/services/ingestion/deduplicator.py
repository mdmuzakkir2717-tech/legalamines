from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.models import Attachment, IngestedMessage
from app.schemas.ingested_message import CanonicalIngestedMessage


def ingest_idempotent(
    db: Session, msg: CanonicalIngestedMessage
) -> tuple[IngestedMessage, bool]:
    """
    Returns (record, is_duplicate).
    If idempotency_key already exists for organization_id, does NOT create a duplicate.
    """
    existing = db.scalar(
        select(IngestedMessage).where(
            IngestedMessage.organization_id == msg.organization_id,
            IngestedMessage.idempotency_key == msg.idempotency_key,
        )
    )
    if existing is not None:
        return existing, True

    record = IngestedMessage(
        organization_id=msg.organization_id,
        idempotency_key=msg.idempotency_key,
        external_message_id=msg.external_message_id,
        source_channel=msg.source_channel,
        sender_email=msg.sender_email,
        reply_to_email=msg.reply_to_email,
        subject=msg.subject,
        body_text=msg.body_text,
        body_html=msg.body_html,
        raw_headers=msg.raw_headers,
        has_headers=msg.has_headers,
        received_at=msg.received_at,
        status="queued",
    )

    for att in msg.attachments:
        record.attachments.append(
            Attachment(
                filename=att.filename,
                mime_type=att.mime_type,
                file_size_bytes=att.file_size_bytes,
                storage_path=att.storage_path,
                sha256_hash=att.sha256_hash,
            )
        )

    db.add(record)
    try:
        db.commit()
        db.refresh(record)
        return record, False
    except IntegrityError:
        db.rollback()
        race_existing = db.scalar(
            select(IngestedMessage).where(
                IngestedMessage.organization_id == msg.organization_id,
                IngestedMessage.idempotency_key == msg.idempotency_key,
            )
        )
        if race_existing is not None:
            return race_existing, True
        raise