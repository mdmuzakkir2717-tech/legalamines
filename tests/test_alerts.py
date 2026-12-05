import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.schemas.triage_output import TriageOutput, Priority, Authenticity
from app.services.notifications.alerts import generate_alert


def make_result(priority):
    return TriageOutput(
        priority=priority,
        confidence=0.95,
        authenticity=Authenticity.VERIFIED,
        reasons=["Legal notice detected"],
    )


def test_p0_creates_alert():
    result = generate_alert("123", "Court summons", make_result(Priority.P0))

    assert result is not None
    assert result.priority == Priority.P0


def test_p1_creates_alert():
    result = generate_alert("123", "Legal notice", make_result(Priority.P1))

    assert result is not None
    assert result.priority == Priority.P1


def test_p2_does_not_create_alert():
    result = generate_alert("123", "Routine notice", make_result(Priority.P2))

    assert result is None


def test_p3_does_not_create_alert():
    result = generate_alert("123", "Promotional email", make_result(Priority.P3))

    assert result is None