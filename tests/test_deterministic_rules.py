
import sys
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.services.triage.deterministic_rules import (
    TriageSignals,
    apply_deterministic_rules,
)


# Deadline tests

def test_deadline_tomorrow_is_p0():
    signals = TriageSignals(deadline_date=date(2026, 11, 28))
    result = apply_deterministic_rules(signals, today=date(2026, 11, 27))
    assert result.recommended_priority == "P0"


def test_overdue_deadline_is_p0():
    signals = TriageSignals(deadline_date=date(2026, 11, 26))
    result = apply_deterministic_rules(signals, today=date(2026, 11, 27))
    assert result.recommended_priority == "P0"


def test_deadline_today_is_p0():
    signals = TriageSignals(deadline_date=date(2026, 11, 27))
    result = apply_deterministic_rules(signals, today=date(2026, 11, 27))
    assert result.recommended_priority == "P0"


def test_deadline_within_seven_days_is_p1():
    signals = TriageSignals(deadline_date=date(2026, 12, 2))
    result = apply_deterministic_rules(signals, today=date(2026, 11, 27))
    assert result.recommended_priority == "P1"


def test_deadline_eight_days_away_is_p2():
    signals = TriageSignals(deadline_date=date(2026, 12, 5))
    result = apply_deterministic_rules(signals, today=date(2026, 11, 27))
    assert result.recommended_priority == "P2"


# Claim amount tests

def test_claim_above_threshold_is_p1():
    signals = TriageSignals(
        claim_amount=1500000,
        company_claim_threshold=1000000,
    )
    result = apply_deterministic_rules(signals)
    assert result.recommended_priority == "P1"


def test_claim_equal_to_threshold_does_not_trigger_p1():
    signals = TriageSignals(
        claim_amount=1000000,
        company_claim_threshold=1000000,
    )
    result = apply_deterministic_rules(signals)
    assert result.recommended_priority == "P2"


def test_negative_claim_amount_is_rejected():
    with pytest.raises(ValueError, match="finite non-negative"):
        TriageSignals(claim_amount=-100)


def test_negative_company_threshold_is_rejected():
    with pytest.raises(ValueError, match="finite non-negative"):
        TriageSignals(company_claim_threshold=-100)


@pytest.mark.parametrize("invalid_amount", [float("nan"), float("inf"), float("-inf")])
def test_non_finite_claim_amount_is_rejected(invalid_amount):
    with pytest.raises(ValueError, match="finite non-negative"):
        TriageSignals(claim_amount=invalid_amount)


@pytest.mark.parametrize("invalid_threshold", [float("nan"), float("inf"), float("-inf")])
def test_non_finite_company_threshold_is_rejected(invalid_threshold):
    with pytest.raises(ValueError, match="finite non-negative"):
        TriageSignals(company_claim_threshold=invalid_threshold)


# Legal notice tests

def test_court_summons_is_p1():
    signals = TriageSignals(court_summons_detected=True)
    result = apply_deterministic_rules(signals)
    assert result.recommended_priority == "P1"


def test_regulatory_notice_is_p1():
    signals = TriageSignals(regulatory_notice_detected=True)
    result = apply_deterministic_rules(signals)
    assert result.recommended_priority == "P1"


def test_statutory_demand_is_p1():
    signals = TriageSignals(statutory_demand_detected=True)
    result = apply_deterministic_rules(signals)
    assert result.recommended_priority == "P1"


# Noise and conflicting signal tests

def test_confirmed_noise_is_p3():
    signals = TriageSignals(confirmed_noise=True)
    result = apply_deterministic_rules(signals)
    assert result.recommended_priority == "P3"


def test_urgent_deadline_overrides_noise():
    signals = TriageSignals(
        confirmed_noise=True,
        deadline_date=date(2026, 11, 28),
    )
    result = apply_deterministic_rules(signals, today=date(2026, 11, 27))
    assert result.recommended_priority == "P0"


def test_court_summons_overrides_noise():
    signals = TriageSignals(
        confirmed_noise=True,
        court_summons_detected=True,
    )
    result = apply_deterministic_rules(signals)
    assert result.recommended_priority == "P1"
