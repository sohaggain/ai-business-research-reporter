# Architecture

## Overview

The AI Business Research & Reporting System is a single FastAPI service that runs a
four-stage agent pipeline — **Search → Extract → Analyze → Report** — and optionally
delivers the finished report to Email or Notion. It is designed to be triggered
on demand (API call) or from an automation platform such as n8n on a schedule.

```mermaid
flowchart TD
    User[User / n8n / Cron] -->|POST /research| API[FastAPI API]
    API --> DB[(PostgreSQL)]
    API --> BG[Background Task]
    BG --> Search[Search Provider<br/>Tavily / SerpAPI]
    Search --> Fetch[Page Fetch + Extraction]
    Fetch --> LLM1[Claude: per-source<br/>fact extraction]
    LLM1 --> Validate1{Pydantic<br/>SourceFacts valid?}
    Validate1 -->|no| Skip[Skip source,<br/>log fetch_error]
    Validate1 -->|yes| Store[(Persist Source)]
    Store --> LLM2[Claude: report<br/>synthesis]
    LLM2 --> Validate2{Pydantic<br/>SynthesizedReport valid?}
    Validate2 -->|no| Review[Status: NEEDS_REVIEW]
    Validate2 -->|yes| Report[(Persist Report)]
    Report --> Deliver{Delivery requested?}
    Deliver -->|email| SMTP[SMTP]
    Deliver -->|notion| Notion[Notion API]
```

## Why a background task instead of a queue

For the expected trigger volume (on-demand research requests, not a
high-throughput stream), FastAPI's `BackgroundTasks` running inside the API
process is simple, has no extra infrastructure, and is sufficient. If job
volume grows enough that a single API replica can't absorb it, the natural
next step is moving `services/orchestrator.py` into a Celery/RQ worker
behind the same Postgres — the orchestrator function is already written as
a plain, DB-session-scoped function with no framework coupling, so this
is a low-risk migration. See **Limitations** in the README.

## Component responsibilities

| Component | Responsibility |
|---|---|
| `api/routes_research.py` | HTTP surface: create/list/get jobs, trigger delivery |
| `services/search_provider.py` | Abstracts the search API (Tavily/SerpAPI/mock) |
| `services/extraction.py` | Fetches a URL and returns clean, size-bounded text |
| `services/analysis.py` | Calls Claude, enforces the Pydantic trust boundary |
| `services/report_builder.py` | Renders a validated report to Markdown |
| `services/delivery_email.py` / `delivery_notion.py` | Side-effecting delivery, isolated per channel |
| `services/orchestrator.py` | Coordinates the pipeline; owns all guardrails |
| `models.py` | SQLAlchemy schema (jobs, sources, reports, deliveries) |
| `schemas.py` | Pydantic I/O models **and** the LLM trust boundary |

## Data flow guarantees

- **Idempotency**: `ResearchJob.request_hash` is a unique SHA-256 of
  `(target_name, topic_focus, max_queries)`. Re-submitting the same request
  returns the existing job.
- **Hard loop termination**: the query plan is capped at
  `MAX_QUERIES_PER_JOB`; there is no unbounded search-refine loop.
- **Independent failure handling**: each source is fetched/extracted/analyzed
  in its own try/except. One bad URL never aborts the job.
- **Fail-closed**: if overall report confidence is below
  `EXTRACTION_MIN_CONFIDENCE`, the job is marked `NEEDS_REVIEW`, not
  `COMPLETED`.
- **Delivery independence**: Email and Notion delivery are separate
  endpoints/calls; a failure in one never blocks or is conflated with the
  other, and every attempt is logged in the `deliveries` table.
