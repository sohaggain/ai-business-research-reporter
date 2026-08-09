# Troubleshooting

## Job stays in `pending` / never progresses

The background task runs in-process via FastAPI `BackgroundTasks`. Check
the API container/process logs for exceptions — `run_research_job` catches
all exceptions at the top level and writes them to `research_jobs.error_message`
with status `failed`, so a stuck `pending` job usually means the process
itself restarted mid-run (e.g. a deploy) rather than a caught error. Re-submit
the same request; the idempotency hash will only return the old job if it's
identical, so consider deleting the stale row if using SQLite for local dev.

## Job completes with status `needs_review`

This is not a bug — it's the fail-closed path. Check `error_message` and the
`sources` for the job:

- `"No source cleared the minimum extraction confidence threshold"` — the
  target likely has thin public web presence for the topic_focus given, or
  `EXTRACTION_MIN_CONFIDENCE` is set too high for this use case. Try a
  broader `topic_focus` or lower the threshold.
- `"Report synthesis failed: ..."` — the model's synthesis response didn't
  validate against `SynthesizedReport`. Check `ANTHROPIC_MODEL` is a valid,
  available model string, and check Anthropic API status.

## `SearchProviderError: TAVILY_API_KEY is not configured`

Set `TAVILY_API_KEY` in `.env`, or set `SEARCH_PROVIDER=serpapi` with
`SERPAPI_API_KEY`, or `SEARCH_PROVIDER=mock` for a credential-free trial run.

## Email delivery always returns `status: failed`

Check the `error_message` on the returned `Delivery` record first. Common
causes: `SMTP_HOST` unset (delivery is refused before attempting a
connection, by design — see `delivery_email.py`), wrong port for your TLS
setting (587 + STARTTLS vs 465 + implicit TLS), or an app-specific password
required by your provider (e.g. Gmail).

## Notion delivery fails with a 404 from the Notion API

The integration (the one that owns `NOTION_API_KEY`) must be explicitly
shared with the target database in Notion's UI — "Share → Invite → your
integration name." A missing share is the most common cause of a 404 that
otherwise looks like a wrong database ID.

## `sqlite3.IntegrityError: UNIQUE constraint failed: sources.job_id, sources.content_hash`

This was a real bug caught during development (see `docs/testing.md`) and
is fixed in this version via in-process dedup in `orchestrator.py`. If you
see it again, it likely means the fix was reverted or a new code path
inserts `Source` rows without going through the orchestrator's dedup set —
check for that first.

## Ruff or pytest fail in CI but pass locally

Almost always a Python version mismatch. This project targets Python 3.11+;
CI pins `3.11` exactly (`.github/workflows/ci.yml`). Confirm your local
interpreter with `python3 --version`.

## Rate limits / 429s from Anthropic or the search provider

`MAX_QUERIES_PER_JOB` and `MAX_SOURCES_PER_QUERY` bound worst-case calls
per job (default 6 × 4 = up to 24 fetches, plus up to 24 extraction calls
and 1 synthesis call to Claude). Lower these in `.env` if you're hitting
provider rate limits; there is no automatic backoff/retry on 429s in this
version (see **Limitations**).
