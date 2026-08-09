from __future__ import annotations

from app.schemas import ReportSection, SynthesizedReport
from app.services.report_builder import build_markdown, collect_citations


def _sample_report() -> SynthesizedReport:
    return SynthesizedReport(
        title="Acme Research Report",
        executive_summary="Acme is a mid-market CRM vendor.",
        sections=[
            ReportSection(heading="Overview", body="Acme sells CRM software.", citation_urls=["https://acme.com"]),
            ReportSection(
                heading="Pricing",
                body="Starts at $49/mo.",
                citation_urls=["https://acme.com/pricing", "https://acme.com"],
            ),
        ],
        overall_confidence=0.72,
    )


def test_build_markdown_contains_all_sections():
    md = build_markdown(_sample_report(), target_name="Acme")
    assert "# Acme Research Report" in md
    assert "## Overview" in md
    assert "## Pricing" in md
    assert "Acme sells CRM software." in md
    assert "72%" in md


def test_collect_citations_dedupes_and_preserves_order():
    citations = collect_citations(_sample_report())
    assert citations == ["https://acme.com", "https://acme.com/pricing"]
