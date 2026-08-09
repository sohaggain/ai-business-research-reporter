"""ORM models.

Design notes
------------
- ``ResearchJob.request_hash`` enforces idempotency: submitting the same
  target + query scope twice returns the existing job instead of creating a
  duplicate (see services/orchestrator.py).
- ``Source.content_hash`` prevents re-processing the same web page twice
  inside one job (e.g. two search queries returning the same URL).
- Delivery attempts (email/Notion) are logged independently per channel so
  that a failure in one channel never blocks or hides the other.
"""
from __future__ import annotations

import enum
import uuid
from datetime import UTC, datetime

from sqlalchemy import (
    JSON,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def _uuid() -> str:
    return str(uuid.uuid4())


def _now() -> datetime:
    return datetime.now(UTC)


class JobStatus(str, enum.Enum):
    PENDING = "pending"
    SEARCHING = "searching"
    EXTRACTING = "extracting"
    ANALYZING = "analyzing"
    NEEDS_REVIEW = "needs_review"
    COMPLETED = "completed"
    FAILED = "failed"


class DeliveryChannel(str, enum.Enum):
    EMAIL = "email"
    NOTION = "notion"


class DeliveryStatus(str, enum.Enum):
    PENDING = "pending"
    SENT = "sent"
    FAILED = "failed"


class ResearchJob(Base):
    __tablename__ = "research_jobs"
    __table_args__ = (UniqueConstraint("request_hash", name="uq_research_jobs_request_hash"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    request_hash: Mapped[str] = mapped_column(String(64), index=True)
    target_name: Mapped[str] = mapped_column(String(255))
    topic_focus: Mapped[str] = mapped_column(String(255), default="general competitive overview")
    status: Mapped[JobStatus] = mapped_column(Enum(JobStatus), default=JobStatus.PENDING, index=True)
    queries_used: Mapped[int] = mapped_column(Integer, default=0)
    sources_found: Mapped[int] = mapped_column(Integer, default=0)
    sources_extracted: Mapped[int] = mapped_column(Integer, default=0)
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)

    sources: Mapped[list[Source]] = relationship(back_populates="job", cascade="all, delete-orphan")
    report: Mapped[Report | None] = relationship(back_populates="job", uselist=False, cascade="all, delete-orphan")
    deliveries: Mapped[list[Delivery]] = relationship(back_populates="job", cascade="all, delete-orphan")


class Source(Base):
    __tablename__ = "sources"
    __table_args__ = (UniqueConstraint("job_id", "content_hash", name="uq_sources_job_content_hash"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    job_id: Mapped[str] = mapped_column(String(36), ForeignKey("research_jobs.id"), index=True)
    query: Mapped[str] = mapped_column(String(500))
    url: Mapped[str] = mapped_column(String(2000))
    title: Mapped[str | None] = mapped_column(String(500), nullable=True)
    content_hash: Mapped[str] = mapped_column(String(64), index=True)
    raw_excerpt: Mapped[str | None] = mapped_column(Text, nullable=True)
    extracted_facts: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    extraction_confidence: Mapped[float] = mapped_column(Float, default=0.0)
    fetch_error: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    job: Mapped[ResearchJob] = relationship(back_populates="sources")


class Report(Base):
    __tablename__ = "reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    job_id: Mapped[str] = mapped_column(String(36), ForeignKey("research_jobs.id"), unique=True, index=True)
    title: Mapped[str] = mapped_column(String(500))
    summary: Mapped[str] = mapped_column(Text)
    sections: Mapped[dict] = mapped_column(JSON)  # list of {heading, body, citations}
    citations: Mapped[dict] = mapped_column(JSON)  # ordered list of source URLs
    markdown: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    job: Mapped[ResearchJob] = relationship(back_populates="report")


class Delivery(Base):
    __tablename__ = "deliveries"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    job_id: Mapped[str] = mapped_column(String(36), ForeignKey("research_jobs.id"), index=True)
    channel: Mapped[DeliveryChannel] = mapped_column(Enum(DeliveryChannel))
    status: Mapped[DeliveryStatus] = mapped_column(Enum(DeliveryStatus), default=DeliveryStatus.PENDING)
    target: Mapped[str] = mapped_column(String(500))  # email address or Notion parent id
    error_message: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    external_reference: Mapped[str | None] = mapped_column(String(500), nullable=True)  # e.g. Notion page id
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    job: Mapped[ResearchJob] = relationship(back_populates="deliveries")
