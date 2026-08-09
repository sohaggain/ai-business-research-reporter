"""Render a validated SynthesizedReport into Markdown and a flat citation list."""
from __future__ import annotations

from datetime import UTC, datetime

from app.schemas import SynthesizedReport


def build_markdown(report: SynthesizedReport, *, target_name: str) -> str:
    generated_at = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
    lines = [
        f"# {report.title}",
        "",
        f"*Generated {generated_at} — AI Business Research & Reporting System*",
        "",
        "## Executive Summary",
        "",
        report.executive_summary,
        "",
    ]
    for section in report.sections:
        lines.append(f"## {section.heading}")
        lines.append("")
        lines.append(section.body)
        if section.citation_urls:
            lines.append("")
            lines.append("Sources: " + ", ".join(f"[{i + 1}]({u})" for i, u in enumerate(section.citation_urls)))
        lines.append("")

    lines.append(f"---\n\n_Overall confidence: {report.overall_confidence:.0%}. Target: {target_name}._")
    return "\n".join(lines)


def collect_citations(report: SynthesizedReport) -> list[str]:
    seen: list[str] = []
    for section in report.sections:
        for url in section.citation_urls:
            if url not in seen:
                seen.append(url)
    return seen
