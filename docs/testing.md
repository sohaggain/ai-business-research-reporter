# Testing

## Running the suite

```bash
pip install -r requirements.txt
ruff check src tests
pytest -v
```

CI (`.github/workflows/ci.yml`) runs both on every push/PR to `main`,
using `SEARCH_PROVIDER=mock` and an in-process SQLite database — no real
external credentials are required to run or validate this project's tests.

## Test layout

```text
tests/
├── conftest.py                        # shared fixtures: in-memory DB, TestClient
├── unit/
│   ├── test_schemas.py                # LLM trust boundary: Pydantic validation
│   ├── test_extraction.py             # HTML fetch/clean, size caps, error handling
│   ├── test_report_builder.py         # Markdown rendering, citation dedup
│   ├── test_orchestrator_helpers.py   # query planning, idempotency hashing
│   ├── test_analysis.py               # robust JSON extraction from model output
│   └── test_security.py               # API key auth dependency
└── integration/
    ├── test_research_flow.py          # full pipeline via the API, idempotency
    └── test_delivery.py               # email/Notion delivery success + failure paths
```

## What's mocked and why

- **Anthropic**: `analysis.Anthropic` is monkeypatched to a fake client
  returning canned, schema-valid JSON, so tests are deterministic and free —
  no real API calls happen in CI.
- **Web fetches**: `respx` intercepts `httpx` calls to mock URLs, so
  extraction tests don't depend on network access or real websites.
- **Search provider**: `SEARCH_PROVIDER=mock` uses `MockSearchProvider`,
  which returns deterministic placeholder URLs without any network call.
- **SMTP / Notion**: intentionally *not* mocked to "succeed" — the delivery
  tests assert the *failure* path when no real credentials are configured,
  which is exactly what CI's environment looks like. This is a real,
  meaningful assertion (the app fails closed and logs the delivery
  attempt) rather than a hollow pass.

## A bug this test suite actually caught

`services/orchestrator.py`'s per-job content-hash dedup originally checked
for duplicates via a database query. Because the SQLAlchemy session is
configured with `autoflush=False` (deliberately, for transaction control),
that query could not see `Source` rows added earlier in the same loop
iteration, so two sources with identical extracted content produced two
rows with the same `(job_id, content_hash)` and violated the DB's unique
constraint. `test_create_and_complete_research_job` caught this on the
first run. Fixed by tracking `seen_content_hashes` in-process for the
duration of a single job run, with the DB constraint kept as a
defense-in-depth backstop. See the inline comment in `orchestrator.py`.

## AI-specific testing

Because model calls are mocked, this suite validates the **contract**
around the LLM (schema enforcement, JSON-recovery robustness, confidence
thresholding, citation cross-checking) rather than the model's actual
output quality. See `docs/ai-architecture.md` → Evaluation for what a real
quality-eval layer would add on top of this.

## Coverage

Run with coverage locally:

```bash
pip install pytest-cov --break-system-packages
pytest --cov=src/app --cov-report=term-missing
```
