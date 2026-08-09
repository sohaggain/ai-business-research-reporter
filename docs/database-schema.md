# Database Schema

```mermaid
erDiagram
    RESEARCH_JOBS ||--o{ SOURCES : has
    RESEARCH_JOBS ||--o| REPORTS : produces
    RESEARCH_JOBS ||--o{ DELIVERIES : logs

    RESEARCH_JOBS {
        string id PK
        string request_hash UK
        string target_name
        string topic_focus
        enum status
        int queries_used
        int sources_found
        int sources_extracted
        float confidence
        string error_message
        datetime created_at
        datetime updated_at
    }

    SOURCES {
        string id PK
        string job_id FK
        string query
        string url
        string title
        string content_hash
        text raw_excerpt
        json extracted_facts
        float extraction_confidence
        string fetch_error
        datetime created_at
    }

    REPORTS {
        string id PK
        string job_id FK "unique"
        string title
        text summary
        json sections
        json citations
        text markdown
        datetime created_at
    }

    DELIVERIES {
        string id PK
        string job_id FK
        enum channel
        enum status
        string target
        string error_message
        string external_reference
        datetime created_at
    }
```

## Notes

- `research_jobs.request_hash` has a unique constraint — this is the
  idempotency mechanism described in `docs/architecture.md`.
- `sources` has a composite unique constraint on `(job_id, content_hash)` as
  a database-level backstop; the primary dedup happens in-process during
  the job run (see the comment in `services/orchestrator.py` explaining why
  a DB-only check isn't sufficient with `autoflush=False`).
- `reports.job_id` is unique — one report per job (a job that needs to be
  re-run should be re-submitted as a new job, not mutated in place, keeping
  reports immutable once written).
- `deliveries` intentionally has no uniqueness constraint — repeated
  delivery attempts (e.g. retries, resending to a different address) are
  all logged as separate rows.
- IDs are UUIDv4 strings rather than auto-increment integers, so job IDs
  are safe to expose in URLs/emails without leaking row counts.
- No Alembic migrations are included in this version — tables are created
  via `Base.metadata.create_all()` at startup. See **Limitations** in the
  README for what changes before this could be called production-ready
  with a live schema history.
