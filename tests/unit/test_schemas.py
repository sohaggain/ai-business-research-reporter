from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.schemas import ReportSection, SourceFacts, SynthesizedReport


def test_source_facts_valid():
    facts = SourceFacts(
        summary="A cloud CRM company.",
        products_or_services=["CRM", "Marketing automation"],
        pricing_signals=["Starts at $49/mo"],
        strengths=["Strong integrations"],
        weaknesses=["Limited free tier"],
        notable_facts=["Founded 2015"],
        confidence=0.8,
    )
    assert facts.confidence == 0.8
    assert len(facts.products_or_services) == 2


def test_source_facts_rejects_out_of_range_confidence():
    with pytest.raises(ValidationError):
        SourceFacts(summary="x", confidence=1.5)


def test_source_facts_caps_item_length():
    long_item = "x" * 1000
    facts = SourceFacts(summary="ok", strengths=[long_item], confidence=0.5)
    assert len(facts.strengths[0]) == 300


def test_source_facts_rejects_too_many_items():
    with pytest.raises(ValidationError):
        SourceFacts(summary="ok", strengths=[f"item-{i}" for i in range(50)], confidence=0.5)


def test_synthesized_report_requires_at_least_one_section():
    with pytest.raises(ValidationError):
        SynthesizedReport(title="t", executive_summary="s", sections=[], overall_confidence=0.5)


def test_synthesized_report_valid():
    report = SynthesizedReport(
        title="Acme Research Report",
        executive_summary="Acme is a mid-market SaaS company.",
        sections=[ReportSection(heading="Overview", body="Acme sells CRM software.", citation_urls=["https://acme.com"])],
        overall_confidence=0.7,
    )
    assert report.sections[0].heading == "Overview"
