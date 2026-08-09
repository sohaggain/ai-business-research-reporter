"""Pydantic schemas.

Two categories live here:

1. API request/response models (standard).
2. "LLM trust boundary" models — every piece of structured data the LLM
   returns is parsed into one of these before it is allowed to touch the
   database or trigger a side effect (email/Notion). If the LLM's raw JSON
   does not validate, the caller treats it as an extraction failure and
   routes to NEEDS_REVIEW rather than guessing.
"""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


# --------------------------------------------------------------------------
# LLM trust boundary
# --------------------------------------------------------------------------
class SourceFacts(BaseModel):
    """Structured facts the LLM is allowed to extract from ONE source.

    The LLM never sees this schema's name; it is instructed to return JSON
    matching this shape, and any deviation fails validation. Free-text
    fields are length-capped to stop the model (or content it was fed)
    from smuggling arbitrarily large payloads through the extraction step.
    """

    summary: str = Field(..., max_length=800)
    products_or_services: list[str] = Field(default_factory=list, max_length=15)
    pricing_signals: list[str] = Field(default_factory=list, max_length=10)
    strengths: list[str] = Field(default_factory=list, max_length=10)
    weaknesses: list[str] = Field(default_factory=list, max_length=10)
    notable_facts: list[str] = Field(default_factory=list, max_length=10)
    confidence: float = Field(..., ge=0.0, le=1.0)

    @field_validator("products_or_services", "pricing_signals", "strengths", "weaknesses", "notable_facts")
    @classmethod
    def _cap_item_length(cls, items: list[str]) -> list[str]:
        return [i[:300] for i in items]


class ReportSection(BaseModel):
    heading: str = Field(..., max_length=150)
    body: str = Field(..., max_length=4000)
    citation_urls: list[str] = Field(default_factory=list, max_length=20)


class SynthesizedReport(BaseModel):
    """Structured output of the final synthesis step."""

    title: str = Field(..., max_length=200)
    executive_summary: str = Field(..., max_length=1500)
    sections: list[ReportSection] = Field(..., min_length=1, max_length=12)
    overall_confidence: float = Field(..., ge=0.0, le=1.0)


# --------------------------------------------------------------------------
# API: requests
# --------------------------------------------------------------------------
class ResearchRequest(BaseModel):
    target_name: str = Field(..., min_length=2, max_length=255, description="Company or competitor name")
    topic_focus: str = Field(
        default="general competitive overview",
        max_length=255,
        description="What to focus research on, e.g. 'pricing and positioning'",
    )
    max_queries: int | None = Field(default=None, ge=1, le=20)


class DeliverEmailRequest(BaseModel):
    to_email: EmailStr


class DeliverNotionRequest(BaseModel):
    parent_database_id: str | None = Field(
        default=None, description="Overrides NOTION_DATABASE_ID from settings if provided"
    )


# --------------------------------------------------------------------------
# API: responses
# --------------------------------------------------------------------------
class SourceOut(BaseModel):
    id: str
    query: str
    url: str
    title: str | None
    extraction_confidence: float
    fetch_error: str | None

    model_config = ConfigDict(from_attributes=True)


class ReportOut(BaseModel):
    id: str
    title: str
    summary: str
    sections: list[dict]
    citations: list[str]
    markdown: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class JobOut(BaseModel):
    id: str
    target_name: str
    topic_focus: str
    status: str
    queries_used: int
    sources_found: int
    sources_extracted: int
    confidence: float
    error_message: str | None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class JobDetailOut(JobOut):
    sources: list[SourceOut] = Field(default_factory=list)
    report: ReportOut | None = None


class DeliveryOut(BaseModel):
    id: str
    channel: str
    status: str
    target: str
    error_message: str | None
    external_reference: str | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
