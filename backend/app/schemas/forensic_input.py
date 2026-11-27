
from typing import Literal
from pydantic import BaseModel, Field


class HeaderAnalysis(BaseModel):
    sender_email: str | None = None
    sender_domain: str | None = None
    reply_to: str | None = None

    spf: Literal["PASS", "FAIL", "NONE", "UNKNOWN"] = "UNKNOWN"
    dkim: Literal["PASS", "FAIL", "NONE", "UNKNOWN"] = "UNKNOWN"
    dmarc: Literal["PASS", "FAIL", "NONE", "UNKNOWN"] = "UNKNOWN"

    reply_to_mismatch: bool = False
    lookalike_domain: bool = False
    evidence: list[str] = Field(default_factory=list)


class IdentifierResult(BaseModel):
    type: str
    value: str
    verification_status: Literal[
        "VERIFIED",
        "NOT_FOUND",
        "UNVERIFIED",
        "NOT_CHECKED"
    ] = "NOT_CHECKED"
    evidence: str | None = None


class DateResult(BaseModel):
    value: str
    type: str
    source_text: str | None = None


class MonetaryClaim(BaseModel):
    amount: float = Field(ge=0)
    currency: str


class AuthenticityResult(BaseModel):
    status: Literal[
        "VERIFIED",
        "LIKELY_AUTHENTIC",
        "UNVERIFIED",
        "SUSPECTED_SCAM"
    ] = "UNVERIFIED"
    reasons: list[str] = Field(default_factory=list)


class TriageSignalsInput(BaseModel):
    court_summons_detected: bool = False
    regulatory_notice_detected: bool = False
    statutory_demand_detected: bool = False
    confirmed_noise: bool = False


class AttachmentForensicResult(BaseModel):
    attachment_id: str
    filename: str
    processing_status: Literal["COMPLETED", "PARTIAL", "FAILED"]

    extracted_text: str = ""

    identifiers: list[IdentifierResult] = Field(default_factory=list)
    dates: list[DateResult] = Field(default_factory=list)
    monetary_claims: list[MonetaryClaim] = Field(default_factory=list)
    statutory_sections: list[str] = Field(default_factory=list)

    authenticity: AuthenticityResult = Field(
        default_factory=AuthenticityResult
    )

    triage_signals: TriageSignalsInput = Field(
        default_factory=TriageSignalsInput
    )

    warnings: list[str] = Field(default_factory=list)


class ForensicAnalysisResult(BaseModel):
    message_id: str
    processing_status: Literal["COMPLETED", "PARTIAL", "FAILED"]

    header_analysis: HeaderAnalysis = Field(
        default_factory=HeaderAnalysis
    )

    email_text: str = ""

    attachments: list[AttachmentForensicResult] = Field(
        default_factory=list
    )

    warnings: list[str] = Field(default_factory=list)
