
from dataclasses import dataclass
from datetime import date
from math import isfinite


@dataclass
class TriageSignals:
    deadline_date: date | None = None
    claim_amount: float | None = None
    company_claim_threshold: float | None = None

    court_summons_detected: bool = False
    regulatory_notice_detected: bool = False
    statutory_demand_detected: bool = False

    confirmed_noise: bool = False

    def __post_init__(self):
        if self.claim_amount is not None:
            if not isfinite(self.claim_amount) or self.claim_amount < 0:
                raise ValueError(
                    "Claim amount must be a finite non-negative number"
                )

        if self.company_claim_threshold is not None:
            if (
                not isfinite(self.company_claim_threshold)
                or self.company_claim_threshold < 0
            ):
                raise ValueError(
                    "Company claim threshold must be a finite non-negative number"
                )


@dataclass
class RuleResult:
    recommended_priority: str
    reasons: list[str]


def apply_deterministic_rules(
    signals: TriageSignals,
    today: date | None = None,
) -> RuleResult:

    today = today or date.today()

    reasons = []
    priority = "P2"

    # Rule 1: Deadline urgency
    if signals.deadline_date is not None:
        days_remaining = (signals.deadline_date - today).days

        if days_remaining <= 1:
            priority = "P0"
            reasons.append(
                "Legal response deadline is overdue, today, or tomorrow"
            )

        elif days_remaining <= 7:
            priority = "P1"
            reasons.append("Legal response deadline is within 7 days")

        else:
            reasons.append(
                f"Legal response deadline detected: {days_remaining} days remaining"
            )

    # Rule 2: Serious legal notice signals
    if signals.court_summons_detected:
        priority = "P0" if priority == "P0" else "P1"
        reasons.append("Court summons detected")

    if signals.regulatory_notice_detected:
        priority = "P0" if priority == "P0" else "P1"
        reasons.append("Regulatory notice detected")

    if signals.statutory_demand_detected:
        priority = "P0" if priority == "P0" else "P1"
        reasons.append("Statutory demand detected")

    # Rule 3: Monetary claim threshold
    if (
        signals.claim_amount is not None
        and signals.company_claim_threshold is not None
        and signals.claim_amount > signals.company_claim_threshold
    ):
        if priority != "P0":
            priority = "P1"

        reasons.append("Claim amount exceeds company threshold")

    # Rule 4: Confirmed noise
    if signals.confirmed_noise and priority == "P2":
        priority = "P3"
        reasons.append("Message confirmed as irrelevant noise")

    elif not reasons:
        reasons.append("No high-priority deterministic signals detected")

    return RuleResult(
        recommended_priority=priority,
        reasons=reasons,
    )
