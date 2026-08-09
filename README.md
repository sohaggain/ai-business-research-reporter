# AI Business Research & Reporting System

![Python](https://img.shields.io/badge/Python-3.11%2B-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688)
![Anthropic Claude](https://img.shields.io/badge/AI-Anthropic%20Claude-8A2BE2)
![PostgreSQL](https://img.shields.io/badge/Database-PostgreSQL-336791)
![Docker](https://img.shields.io/badge/Docker-Ready-2496ED)
![Tests](https://img.shields.io/badge/Tests-32%20passing-brightgreen)
![License](https://img.shields.io/badge/License-MIT-yellow)

An AI agent pipeline that turns a company name into a cited, structured
competitive research report: **Search → Extract → Analyze → Report**, with
one-click delivery to Email or Notion.

## Table of Contents

- [Project Overview](#project-overview)
- [Business Problem](#business-problem)
- [Solution](#solution)
- [Key Features](#key-features)
- [Use Cases](#use-cases)
- [System Architecture](#system-architecture)
- [Workflow](#workflow)
- [Tech Stack](#tech-stack)
- [Project Structure](#project-structure)
- [Installation](#installation)
- [Environment Variables](#environment-variables)
- [API Documentation](#api-documentation)
- [AI Architecture](#ai-architecture)
- [Database Design](#database-design)
- [Screenshots](#screenshots)
- [Demo Video](#demo-video)
- [Live Demo](#live-demo)
- [Testing](#testing)
- [Security](#security)
- [Error Handling](#error-handling)
- [Cost Considerations](#cost-considerations)
- [Limitations](#limitations)
- [Future Improvements](#future-improvements)
- [Troubleshooting](#troubleshooting)
- [Author](#author)
- [License](#license)

## Project Overview

Manually researching a competitor — reading their site, pricing page,
recent news, and reviews, then writing up a summary — is slow, repetitive,
and inconsistent between whoever does it. This project automates that
workflow end to end: given a company name and a research focus, it plans a
bounded set of search queries, fetches and cleans the resulting pages,
extracts structured facts per source with Claude, synthesizes those facts
into one cited report, and can deliver that report straight to a
stakeholder's inbox or a shared Notion workspace.

It's built for a business owner, sales/marketing team, or consultant who
needs a first-pass competitive brief without spending an afternoon on it —
not as a replacement for deep analyst work, but as a fast, consistent
starting point that always cites where each claim came from.

## Business Problem

Competitive research is high-value but low-leverage manual work: the same
handful of steps (search, read, summarize, distribute) repeated for every
competitor, every quarter. It doesn't scale with a growing prospect or
competitor list, and quality varies by who's doing it and how much time
they have.

## Solution

A single API call kicks off an agent pipeline that performs the research
and produces a ready-to-share Markdown report with source citations,
persisted for later reference and deliverable to Email or Notion without
manual copy-paste.

## Key Features

- **Bounded, deterministic query planning** — no runaway search loops; a
  fixed, inspectable query plan capped by `MAX_QUERIES_PER_JOB`.
- **Pluggable search backend** — Tavily or SerpAPI in production, a Mock
  provider for credential-free local development.
- **Untrusted-content-safe extraction** — fetched web text is explicitly
  treated as data, not instructions, at the prompt level.
- **Schema-validated AI output** — every LLM response is parsed through a
  Pydantic model before it can touch the database or trigger a delivery.
- **Idempotent job creation** — re-submitting the same request returns the
  original job instead of duplicating work and spend.
- **Fail-closed confidence gating** — low-confidence research is marked
  `needs_review`, never silently presented as a finished report.
- **Independent multi-channel delivery** — Email and Notion delivery are
  logged and can fail independently of each other and of the research job.

## Use Cases

- A sales team runs this before a discovery call to get a quick,
  cited snapshot of the prospect's current vendor.
- A founder tracks how a handful of competitors' public positioning shifts
  quarter over quarter, delivered straight into a shared Notion database.
- A consultant automates the first draft of a client's competitive
  landscape section, then edits from a structured, sourced starting point
  instead of a blank page.

## System Architecture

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
    Validate2 -->|no| Review[Status: needs_review]
    Validate2 -->|yes| Report[(Persist Report)]
    Report --> Deliver{Delivery requested?}
    Deliver -->|email| SMTP[SMTP]
    Deliver -->|notion| Notion[Notion API]
```

Full component breakdown, guarantees, and rationale: [`docs/architecture.md`](docs/architecture.md).

## Workflow

```text
POST /research {target_name, topic_focus}
  ↓
Build bounded query plan (deterministic, capped)
  ↓
Search each query (Tavily/SerpAPI/mock) → dedupe URLs
  ↓
Fetch + clean-text each URL (independent failure per source)
  ↓
Claude: extract structured facts per source → validate (Pydantic)
  ↓
Keep only sources above confidence threshold
  ↓
Claude: synthesize final report from validated facts → validate (Pydantic)
  ↓
Cross-check citations against real gathered URLs
  ↓
Persist report (status: completed | needs_review)
  ↓
Optional: POST /research/{id}/deliver/email or /deliver/notion
```

## Tech Stack

| Category | Technologies |
|---|---|
| Language | Python 3.11 |
| Backend | FastAPI, Pydantic v2, Uvicorn |
| Database | PostgreSQL, SQLAlchemy 2.0 (SQLite supported for local/dev/tests) |
| AI | Anthropic Claude (`claude-sonnet-5` by default) |
| Search | Tavily API, SerpAPI (swappable via config) |
| Extraction | httpx, BeautifulSoup4 |
| Integrations | SMTP (email), Notion API |
| DevOps | Docker, docker-compose, GitHub Actions CI |
| Testing | pytest, pytest-asyncio, respx (HTTP mocking) |
| Quality | ruff (lint) |

## Project Structure

```text
ai-business-research-reporter/
├── src/app/
│   ├── main.py                  # FastAPI app, lifespan, health check
│   ├── config.py                # Settings (env-driven, validated)
│   ├── database.py              # SQLAlchemy engine/session
│   ├── models.py                # ORM: jobs, sources, reports, deliveries
│   ├── schemas.py                # Pydantic I/O + LLM trust-boundary models
│   ├── api/routes_research.py   # HTTP endpoints
│   ├── services/
│   │   ├── search_provider.py   # Tavily / SerpAPI / Mock
│   │   ├── extraction.py        # Fetch + clean-text
│   │   ├── analysis.py          # Claude calls + schema validation
│   │   ├── report_builder.py    # Markdown rendering
│   │   ├── delivery_email.py    # SMTP delivery
│   │   ├── delivery_notion.py   # Notion API delivery
│   │   └── orchestrator.py      # Pipeline coordination + guardrails
│   ├── prompts/                 # Documented prompt templates
│   └── core/                    # logging, API-key security
├── tests/{unit,integration}/    # 32 tests, see docs/testing.md
├── docker/Dockerfile
├── docker-compose.yml
├── .github/workflows/ci.yml
└── docs/                        # architecture, api, security, ai-architecture,
                                  # database-schema, deployment, testing, troubleshooting
```

## Installation

```bash
git clone <this-repo>
cd ai-business-research-reporter
cp .env.example .env    # fill in your API keys
docker compose up --build
```

Full instructions, including running without Docker: [`docs/setup.md`](docs/setup.md).

## Prerequisites

- Python 3.11+ (if running without Docker)
- PostgreSQL 14+ (or `docker-compose up` provisions one)
- Anthropic API key
- Tavily or SerpAPI key (or `SEARCH_PROVIDER=mock` for a credential-free trial)
- Optional: SMTP credentials, Notion integration token

## Environment Variables

See [`.env.example`](.env.example) for the complete, documented list.
Highlights:

| Variable | Purpose |
|---|---|
| `API_KEY` | Static key required in `X-API-Key` header (blank disables auth — dev only) |
| `DATABASE_URL` | PostgreSQL (or SQLite) connection string |
| `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL` | Claude access |
| `SEARCH_PROVIDER`, `TAVILY_API_KEY`, `SERPAPI_API_KEY` | Search backend |
| `MAX_QUERIES_PER_JOB`, `MAX_SOURCES_PER_QUERY`, `EXTRACTION_MIN_CONFIDENCE` | Agent loop guardrails |
| `SMTP_HOST` … `REPORT_FROM_EMAIL` | Email delivery |
| `NOTION_API_KEY`, `NOTION_DATABASE_ID` | Notion delivery |

No real secrets are ever committed — only placeholders in `.env.example`.

## API Documentation

Full endpoint reference with request/response examples:
[`docs/api.md`](docs/api.md). Interactive Swagger UI is auto-generated by
FastAPI at `/docs` once the server is running.

## AI Architecture

Model, prompt design, the LLM trust boundary, hallucination guardrails, and
what's not yet covered by automated evaluation:
[`docs/ai-architecture.md`](docs/ai-architecture.md).

## Database Design

Full ER diagram and design rationale (idempotency keys, dedup constraints,
why deliveries have no uniqueness constraint): [`docs/database-schema.md`](docs/database-schema.md).

## Screenshots

Not yet captured — see [Screenshot Plan](#screenshot-plan-for-capture) below.
Once captured, they'll live at:

```text
docs/screenshots/01-swagger-docs.png
docs/screenshots/02-create-job-response.png
docs/screenshots/03-completed-job-report.png
docs/screenshots/04-database-tables.png
docs/screenshots/05-notion-delivered-page.png
```

### Screenshot Plan (for capture)

1. FastAPI Swagger UI (`/docs`) showing the `/research` endpoints
2. `POST /research` request + `202 Accepted` response in a REST client
3. `GET /research/{id}` showing a `completed` job with its report
4. Postgres tables (`research_jobs`, `sources`, `reports`, `deliveries`) in a DB client
5. A delivered report as a Notion page

## Demo Video

Demo video will be added after implementation review.

**Planned script (≈2 minutes):**

| Time | Content |
|---|---|
| 0:00–0:20 | The problem: manual competitor research is slow and inconsistent |
| 0:20–0:40 | Architecture: Search → Extract → Analyze → Report, with the trust boundary highlighted |
| 0:40–1:30 | Live demo: trigger a job via curl/Swagger, show it move through statuses, open the completed report |
| 1:30–1:50 | Tech stack callout: FastAPI, Claude, Postgres, Docker |
| 1:50–2:00 | Business value: minutes instead of an afternoon, consistent and cited |

## Live Demo

Not publicly deployed yet.

## Testing

```bash
pip install -r requirements.txt
ruff check src tests
pytest -v
```

**32 tests, all passing; ruff lint-clean.** Full breakdown of what's
covered, what's mocked and why, and a real bug the suite caught during
development: [`docs/testing.md`](docs/testing.md).

## Security

API-key auth, prompt-injection guardrails on untrusted web content, the
LLM-output trust boundary, secrets handling, and honestly-disclosed gaps
(no in-app rate limiting, no RBAC): [`docs/security.md`](docs/security.md).

## Error Handling

- **Search failures** — a failing query is logged and skipped; other
  queries in the plan still run.
- **Fetch/extraction failures** — logged per-source (`Source.fetch_error`);
  never abort the job.
- **LLM extraction/synthesis failures** — raise `AnalysisError`, caught by
  the orchestrator, which routes the job to `needs_review` rather than
  guessing at malformed output.
- **Delivery failures** (SMTP/Notion) — caught, logged to the `deliveries`
  table with `status=failed` and an `error_message`, returned as a normal
  `200` response (not a 5xx) so the caller can inspect and retry.
- **Unhandled exceptions** anywhere in a job run are caught at the
  top level (`run_research_job`) and recorded on the job as `status=failed`
  with the exception message — a job can never hang silently on an
  uncaught error.

## Cost Considerations

Each completed job makes up to `MAX_QUERIES_PER_JOB` search calls, up to
`MAX_QUERIES_PER_JOB × MAX_SOURCES_PER_QUERY` page fetches and matching
Claude extraction calls, plus one Claude synthesis call. With the defaults
(6 queries × 4 sources), that's a worst case of 24 search-provider calls
and 25 Claude calls per job — actual usage is typically lower once
duplicate URLs and failed fetches are excluded. Tune `MAX_QUERIES_PER_JOB`
and `MAX_SOURCES_PER_QUERY` down for cost-sensitive deployments. No
specific dollar estimate is given here since it depends on your Anthropic
model choice and search provider's pricing tier at the time you deploy.

## Limitations

Honest, current gaps in this version:

- Background jobs run in-process (`BackgroundTasks`), not on a dedicated
  worker queue — fine for on-demand usage, a bottleneck at high volume
  (see `docs/architecture.md` for the migration path).
- No Alembic migrations; schema is created via `create_all()` at startup.
- No automated AI-quality evaluation suite — schema validation checks
  structure, not semantic accuracy.
- No in-app rate limiting on the API itself.
- No RBAC — one API key can do everything.
- No retry/backoff on transient search or LLM API failures within a run
  (a failed source is skipped, not retried, in the same job).
- Deterministic (not LLM-generated) query planning — predictable and
  auditable, but won't adapt its search strategy mid-job the way a more
  autonomous agent could.

## Future Improvements

- Move orchestration to a Celery/RQ worker for horizontal scaling.
- Add Alembic migrations.
- Add a small labeled eval set + LLM-as-judge scoring for report quality.
- Add per-caller API keys and basic RBAC.
- Add retry-with-backoff for transient provider failures.
- Add a Slack delivery channel alongside Email/Notion.
- Add PDF export of the Markdown report.

## Troubleshooting

Common issues (stuck jobs, `needs_review` causes, SMTP/Notion delivery
failures, the dedup bug this project's tests caught) and how to resolve
them: [`docs/troubleshooting.md`](docs/troubleshooting.md).

## Author

**Sohag Gain**
AI Automation Engineer | AI Agent Engineer | AI Solutions Builder | Entrepreneur

- Website: [sohaggain.com](https://sohaggain.com)
- GitHub: [github.com/sohaggain](https://github.com/sohaggain)
- LinkedIn: [linkedin.com/in/sohaggain](https://www.linkedin.com/in/sohaggain/)

## License

MIT — see [LICENSE](LICENSE). Free to use, modify, and distribute with
attribution.
