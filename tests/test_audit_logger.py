
import sys
import uuid
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.schemas.triage_output import TriageOutput, Priority, Authenticity
from app.services.notifications.audit_logger import (
    log_triage_decision,
    persist_audit_event,
    get_audit_events,
    verify_audit_chain,
)


def make_result():
    return TriageOutput(
        priority=Priority.P1,
        confidence=0.92,
        authenticity=Authenticity.VERIFIED,
        reasons=["Court summons detected"],
        requires_human_review=True,
        review_reasons=["Manual verification required"],
    )


def test_audit_event_records_triage_decision():
    event = log_triage_decision("test-123", make_result())

    assert event.priority == "P1"
    assert event.confidence == 0.92
    assert event.event_hash
    assert len(event.event_hash) == 64
    assert event.previous_hash is None


def test_valid_audit_chain_passes():
    first = log_triage_decision("test-123", make_result())

    second = log_triage_decision(
        "test-456",
        make_result(),
        previous_hash=first.event_hash,
    )

    assert verify_audit_chain([first, second]) is True


def test_modified_event_fails_verification():
    first = log_triage_decision("test-123", make_result())

    second = log_triage_decision(
        "test-456",
        make_result(),
        previous_hash=first.event_hash,
    )

    modified_first = first.model_copy(update={"priority": "P0"})

    assert verify_audit_chain([modified_first, second]) is False


def test_persist_audit_event_adds_and_flushes_without_committing():
    db = MagicMock()
    message_id = uuid.uuid4()

    event = log_triage_decision(str(message_id), make_result())

    record = persist_audit_event(db, event)

    assert record.ingested_message_id == message_id
    assert record.event_type == "TRIAGE_DECISION"
    assert record.event_hash == event.event_hash

    db.add.assert_called_once_with(record)
    db.flush.assert_called_once()
    db.commit.assert_not_called()
    db.rollback.assert_not_called()


def test_persist_audit_event_rejects_invalid_uuid():
    db = MagicMock()

    event = log_triage_decision("not-a-uuid", make_result())

    try:
        persist_audit_event(db, event)
        assert False, "Expected ValueError for invalid UUID"
    except ValueError as exc:
        assert "valid UUID" in str(exc)

    db.add.assert_not_called()
    db.flush.assert_not_called()


def test_get_audit_events_reconstructs_events():
    db = MagicMock()
    message_id = uuid.uuid4()

    first = log_triage_decision(str(message_id), make_result())
    second = log_triage_decision(
        str(message_id),
        make_result(),
        previous_hash=first.event_hash,
    )

    def make_record(event):
        return SimpleNamespace(
            ingested_message_id=message_id,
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

    db.scalars.return_value.all.return_value = [
        make_record(first),
        make_record(second),
    ]

    retrieved = get_audit_events(db, message_id)

    assert len(retrieved) == 2
    assert retrieved[0].event_hash == first.event_hash
    assert retrieved[1].event_hash == second.event_hash
    assert verify_audit_chain(retrieved) is True


def test_empty_audit_chain_is_valid():
    assert verify_audit_chain([]) is True
