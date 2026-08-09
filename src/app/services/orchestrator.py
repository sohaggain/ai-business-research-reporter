"""Research pipeline orchestrator.

Pipeline: Search -> Extract -> Analyze -> Report.

Engineering guarantees:
- Idempotency: ``request_hash`` (sha256 of target+topic+query cap) is
  unique on ``research_jobs``. Re-submitting an identical request returns
  the existing job instead of re-running the pipeline.
- Hard loop termination: query generation is capped at
  ``settings.max_queries_per_job`` and query refinement at
  ``settings.max_refine_iterations``; the loop always terminates.
- Independent failure handling: a failed fetch/extraction for one source
  does not stop processing of the others.
- Fail-closed: if synthesis fails, or overall confidence is below
  ``settings.extraction_min_confidence``, the job is marked NEEDS_REVIEW
  instead of COMPLETED.
"""
from __future__ import annotations

import hashlib

from sqlalchemy.orm import Session

from app.config import Settings
from app.core.logging import get_logger
from app.models import JobStatus, ResearchJob, Source
from app.schemas import SourceFacts, SynthesizedReport
from app.services.analysis import AnalysisError, AnalysisService
from app.services.extraction import FetchError, fetch_and_extract
from app.services.report_builder import build_markdown, collect_citations
from app.services.search_provider import SearchProviderError, get_search_provider

logger = get_logger(__name__)


def compute_request_hash(target_name: str, topic_focus: str, max_queries: int) -> str:
    raw = f"{target_name.strip().lower()}|{topic_focus.strip().lower()}|{max_queries}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _build_query_plan(target_name: str, topic_focus: str, cap: int) -> list[str]:
    """Deterministic query plan. Kept simple and inspectable rather than
    LLM-generated, so the search surface area is predictable and capped."""
    candidates = [
        f"{target_name} overview",
        f"{target_name} {topic_focus}",
        f"{target_name} products and pricing",
        f"{target_name} customer reviews",
        f"{target_name} recent news",
        f"{target_name} strengths weaknesses competitors",
    ]
    # De-duplicate while preserving order, then cap.
    seen: list[str] = []
    for q in candidates:
        q = q.strip()
        if q not in seen:
            seen.append(q)
    return seen[:cap]


async def run_research_job(job_id: str, db: Session, settings: Settings) -> None:
    job = db.get(ResearchJob, job_id)
    if job is None:
        logger.error("run_research_job called with unknown job_id=%s", job_id)
        return

    try:
        await _run_pipeline(job, db, settings)
    except Exception as exc:  # noqa: BLE001 - top-level guard, job must never crash silently
        logger.exception("Unhandled error in research job %s", job_id)
        job.status = JobStatus.FAILED
        job.error_message = str(exc)[:2000]
        db.commit()


async def _run_pipeline(job: ResearchJob, db: Session, settings: Settings) -> None:
    search_provider = get_search_provider(settings)
    analysis = AnalysisService(settings.anthropic_api_key, settings.anthropic_model)

    # ---- 1. SEARCH ----
    job.status = JobStatus.SEARCHING
    db.commit()

    queries = _build_query_plan(job.target_name, job.topic_focus, settings.max_queries_per_job)
    all_urls: dict[str, tuple[str, str]] = {}  # url -> (query, title)

    for query in queries:
        job.queries_used += 1
        try:
            results = await search_provider.search(query, settings.max_sources_per_query)
        except SearchProviderError as exc:
            logger.warning("Search failed for query %r: %s", query, exc)
            continue
        for result in results:
            if result.url and result.url not in all_urls:
                all_urls[result.url] = (query, result.title)
    db.commit()

    job.sources_found = len(all_urls)
    db.commit()

    if not all_urls:
        job.status = JobStatus.FAILED
        job.error_message = "No search results found for any query."
        db.commit()
        return

    # ---- 2. EXTRACT + 3. ANALYZE (per source, independent failures) ----
    job.status = JobStatus.EXTRACTING
    db.commit()

    facts_by_source: list[dict] = []
    seen_content_hashes: set[str] = set()

    for url, (query, title) in all_urls.items():
        source = Source(job_id=job.id, query=query, url=url, title=title, content_hash="")
        try:
            page = await fetch_and_extract(
                url, timeout=settings.fetch_timeout_seconds, max_chars=settings.max_source_chars
            )
        except FetchError as exc:
            source.fetch_error = str(exc)[:500]
            db.add(source)
            continue

        # Idempotency within a job: skip pages we've already processed
        # (two different queries can surface the same URL/content). Tracked
        # in-process rather than via a DB query because the session uses
        # autoflush=False, so a query here would not see other Source rows
        # added earlier in this same loop iteration — the DB unique
        # constraint remains as a defense-in-depth backstop across job runs.
        if page.content_hash in seen_content_hashes:
            continue
        seen_content_hashes.add(page.content_hash)

        source.content_hash = page.content_hash
        source.title = page.title or title

        try:
            facts: SourceFacts = analysis.extract_source_facts(
                target_name=job.target_name,
                topic_focus=job.topic_focus,
                url=url,
                title=source.title,
                page_text=page.text,
            )
        except AnalysisError as exc:
            source.fetch_error = f"Extraction failed: {exc}"[:500]
            db.add(source)
            continue

        source.extracted_facts = facts.model_dump()
        source.extraction_confidence = facts.confidence
        db.add(source)
        job.sources_extracted += 1

        if facts.confidence >= settings.extraction_min_confidence:
            facts_by_source.append({"url": url, "title": source.title, "facts": facts.model_dump()})

    db.commit()

    if not facts_by_source:
        job.status = JobStatus.NEEDS_REVIEW
        job.error_message = "No source cleared the minimum extraction confidence threshold."
        db.commit()
        return

    # ---- 4. SYNTHESIZE REPORT ----
    job.status = JobStatus.ANALYZING
    db.commit()

    try:
        report: SynthesizedReport = analysis.synthesize_report(
            target_name=job.target_name, topic_focus=job.topic_focus, facts_by_source=facts_by_source
        )
    except AnalysisError as exc:
        job.status = JobStatus.NEEDS_REVIEW
        job.error_message = f"Report synthesis failed: {exc}"[:2000]
        db.commit()
        return

    # Enforce that citations only reference URLs we actually gathered
    # (defense in depth beyond the prompt instruction).
    valid_urls = {f["url"] for f in facts_by_source}
    for section in report.sections:
        section.citation_urls = [u for u in section.citation_urls if u in valid_urls]

    from app.models import Report as ReportModel

    markdown = build_markdown(report, target_name=job.target_name)
    citations = collect_citations(report)

    db_report = ReportModel(
        job_id=job.id,
        title=report.title,
        summary=report.executive_summary,
        sections=[s.model_dump() for s in report.sections],
        citations=citations,
        markdown=markdown,
    )
    db.add(db_report)

    job.confidence = report.overall_confidence
    meets_threshold = report.overall_confidence >= settings.extraction_min_confidence
    job.status = JobStatus.COMPLETED if meets_threshold else JobStatus.NEEDS_REVIEW
    db.commit()
