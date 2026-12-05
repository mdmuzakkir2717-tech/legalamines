"""Pydantic response contract matching the supplied triage JSON."""

from __future__ import annotations
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


class HeaderAnalysis(BaseModel):
    model_config = ConfigDict(extra="forbid")
    spf: str = "UNKNOWN"
    dkim: str = "UNKNOWN"
    dmarc: str = "UNKNOWN"
    sender_domain: str = ""
    reply_to_mismatch: bool = False


class Identifier(BaseModel):
    model_config = ConfigDict(extra="forbid")
    type: str
    value: str
    verification_status: Literal["VERIFIED", "UNVERIFIED", "INVALID", "NOT_FOUND"]
    evidence: str


class ExtractedDate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    value: str
    type: str


class MonetaryClaim(BaseModel):
    model_config = ConfigDict(extra="forbid")
    amount: int | float
    currency: str


class Authenticity(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["VERIFIED", "UNVERIFIED", "SUSPICIOUS", "FAILED"]
    reasons: list[str] = Field(default_factory=list)


class ForensicOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    message_id: str
    processing_status: Literal["COMPLETED", "FAILED", "PARTIAL"]
    header_analysis: HeaderAnalysis
    extracted_text: str
    identifiers: list[Identifier] = Field(default_factory=list)
    dates: list[ExtractedDate] = Field(default_factory=list)
    monetary_claims: list[MonetaryClaim] = Field(default_factory=list)
    statutory_sections: list[str] = Field(default_factory=list)
    authenticity: Authenticity
    warnings: list[str] = Field(default_factory=list)
