from pydantic import BaseModel
from datetime import datetime, timezone

from app.schemas.triage_output import TriageOutput, Priority


class AlertEvent(BaseModel):
    ingested_message_id: str
    priority: Priority
    subject: str
    message: str
    created_at: datetime


def generate_alert(
    ingested_message_id: str,
    subject: str,
    result: TriageOutput,
) -> AlertEvent | None:

    if result.priority not in (Priority.P0, Priority.P1):
        return None

    return AlertEvent(
        ingested_message_id=ingested_message_id,
        priority=result.priority,
        subject=subject,
        message=(
            f"{result.priority.value} legal notice requires attention. "
            + " ".join(result.reasons)
        ),
        created_at=datetime.now(timezone.utc),
    )