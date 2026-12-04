
import hashlib
import json
import logging
import uuid

from datetime import datetime, timezone

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import AuditLog
from app.schemas.triage_output import TriageOutput


logger = logging.getLogger("legalamines.audit")


class AuditEvent(BaseModel):
    ingested_message_id: str
    priority: str
    confidence: float
    authenticity: str
    reasons: list[str]
    requires_human_review: bool
    review_reasons: list[str]
    timestamp: datetime

    previous_hash: str | None = None
    event_hash: str


def calculate_event_hash(event_data: dict) -> str:
    """Calculate a deterministic SHA-256 hash for an audit event."""
    canonical_data = json.dumps(
        event_data,
        sort_keys=True,
        separators=(",", ":"),
    )

    return hashlib.sha256(
        canonical_data.encode("utf-8")
    ).hexdigest()


def _event_data_for_hash(event: AuditEvent) -> dict:
    """Return the exact fields used when the event hash was generated."""
    return {
        "ingested_message_id": event.ingested_message_id,
        "priority": event.priority,
        "confidence": event.confidence,
        "authenticity": event.authenticity,
        "reasons": event.reasons,
        "requires_human_review": event.requires_human_review,
        "review_reasons": event.review_reasons,
        "timestamp": event.timestamp.isoformat(),
        "previous_hash": event.previous_hash,
    }


def log_triage_decision(
    ingested_message_id: str,
    result: TriageOutput,
    previous_hash: str | None = None,
) -> AuditEvent:
    """
    Create a hash-chained audit event.

    This function does not access or modify the database.
    """
    event_data = {
        "ingested_message_id": str(ingested_message_id),
        "priority": result.priority.value,
        "confidence": result.confidence,
        "authenticity": result.authenticity.value,
        "reasons": result.reasons,
        "requires_human_review": result.requires_human_review,
        "review_reasons": result.review_reasons,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "previous_hash": previous_hash,
    }

    event_hash = calculate_event_hash(event_data)

    event = AuditEvent(
        **{
            **event_data,
            "timestamp": datetime.fromisoformat(event_data["timestamp"]),
        },
        event_hash=event_hash,
    )

    logger.info("Audit event created: %s", event.model_dump_json())

    return event


def persist_audit_event(
    db: Session,
    event: AuditEvent,
) -> AuditLog:
    """
    Add an audit event to the current database transaction.

    Does not commit or roll back. The caller owns the transaction.
    """
    try:
        message_id = uuid.UUID(event.ingested_message_id)
    except (ValueError, TypeError, AttributeError) as exc:
        raise ValueError(
            "ingested_message_id must be a valid UUID for database persistence"
        ) from exc

    record = AuditLog(
        ingested_message_id=message_id,
        event_type="TRIAGE_DECISION",
        event_data={
            "priority": event.priority,
            "confidence": event.confidence,
            "authenticity": event.authenticity,
            "reasons": event.reasons,
            "requires_human_review": event.requires_human_review,
            "review_reasons": event.review_reasons,
            "timestamp": event.timestamp.isoformat(),
        },
        previous_hash=event.previous_hash,
        event_hash=event.event_hash,
    )

    db.add(record)
    db.flush()

    return record


def get_audit_events(
    db: Session,
    ingested_message_id: uuid.UUID,
) -> list[AuditEvent]:
    """Retrieve audit events for one message in chronological order."""
    records = db.scalars(
        select(AuditLog)
        .where(AuditLog.ingested_message_id == ingested_message_id)
        .order_by(AuditLog.created_at.asc(), AuditLog.id.asc())
    ).all()

    events = []

    for record in records:
        data = record.event_data

        events.append(
            AuditEvent(
                ingested_message_id=str(record.ingested_message_id),
                priority=data["priority"],
                confidence=data["confidence"],
                authenticity=data["authenticity"],
                reasons=data["reasons"],
                requires_human_review=data["requires_human_review"],
                review_reasons=data["review_reasons"],
                timestamp=datetime.fromisoformat(data["timestamp"]),
                previous_hash=record.previous_hash,
                event_hash=record.event_hash,
            )
        )

    return events


def verify_audit_chain(events: list[AuditEvent]) -> bool:
    """Verify event hashes and links in a supplied chain."""
    expected_previous_hash = None

    for event in events:
        if event.previous_hash != expected_previous_hash:
            return False

        calculated_hash = calculate_event_hash(
            _event_data_for_hash(event)
        )

        if calculated_hash != event.event_hash:
            return False

        expected_previous_hash = event.event_hash

    return True
