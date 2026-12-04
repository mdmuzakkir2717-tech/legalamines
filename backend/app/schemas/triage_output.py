
from enum import Enum
from pydantic import BaseModel, Field


class Priority(str, Enum):
    P0 = "P0"
    P1 = "P1"
    P2 = "P2"
    P3 = "P3"


class Authenticity(str, Enum):
    VERIFIED = "VERIFIED"
    LIKELY_AUTHENTIC = "LIKELY_AUTHENTIC"
    UNVERIFIED = "UNVERIFIED"
    SUSPECTED_SCAM = "SUSPECTED_SCAM"


class IdentifierReview(BaseModel):
    identifier_type: str
    identifier_value: str
    verification_status: str
    evidence: str | None = None


class TriageOutput(BaseModel):
    priority: Priority
    confidence: float = Field(ge=0.0, le=1.0)
    authenticity: Authenticity
    reasons: list[str] = Field(default_factory=list)
    requires_human_review: bool = False
    review_reasons: list[str] = Field(default_factory=list)
    identifier_reviews: list[IdentifierReview] = Field(
        default_factory=list
    )
