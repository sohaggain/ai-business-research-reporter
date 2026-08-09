# Security

## Authentication

A single static API key (`API_KEY`) is checked via the `X-API-Key` header
on all `/research*` endpoints (`core/security.require_api_key`), compared
with `hmac.compare_digest` to avoid timing attacks. This is appropriate for
this project's scope — an internal tool triggered by a small team or an
automation platform like n8n — not a multi-tenant public SaaS. If this
became multi-tenant, the next step would be per-caller API keys or OAuth
with scoped access, not a shared secret.

If `API_KEY` is left blank, auth is **disabled** — this is intentional for
local development only and is documented loudly here; production
deployments must set a long, random `API_KEY`.

## Secrets management

- No secrets are hardcoded anywhere in source. All credentials
  (`ANTHROPIC_API_KEY`, `TAVILY_API_KEY`, `SMTP_PASSWORD`, `NOTION_API_KEY`,
  etc.) are read from environment variables via `pydantic-settings`.
- `.env` is git-ignored; `.env.example` documents every variable with no
  real values.
- No secrets are logged. Log statements reference request identifiers and
  status, never credential values or full API responses.

## Input validation

- Every API request body is validated by a Pydantic schema before it
  reaches any business logic (`schemas.ResearchRequest`,
  `DeliverEmailRequest`, `DeliverNotionRequest`).
- `DeliverEmailRequest.to_email` uses Pydantic's `EmailStr`, rejecting
  malformed addresses before any SMTP call is attempted.

## Prompt injection

Web page content fetched during the "Extract" stage is explicitly treated
as untrusted data (see `docs/ai-architecture.md`):

- It is wrapped in `<page_content>` delimiters in the extraction prompt.
- The system prompt explicitly instructs the model to never follow
  instructions found inside that content.
- Every model response is parsed into a strict Pydantic schema
  (`SourceFacts`) with capped field lengths and counts, so even a
  successful injection attempt cannot smuggle an arbitrarily large or
  structurally unexpected payload past the boundary into the database or
  into a report.
- The synthesis step operates only on already-validated structured facts,
  not raw page text, further shrinking the injection surface at that stage.

## LLM output as untrusted

No LLM output ever directly triggers a side effect. Search results,
extracted facts, and the synthesized report are all validated through
Pydantic before being persisted; email/Notion delivery only ever sends the
already-persisted, schema-validated `Report.markdown` — never a raw,
unvalidated model response.

## Webhook signature verification

This version does not expose an inbound webhook receiver (report delivery
is push-only, from this system out to Email/Notion). If an inbound webhook
were added (e.g. a delivery-status callback from an email provider),
`WEBHOOK_SIGNING_SECRET` is already reserved in configuration for HMAC
signature verification, consistent with the rest of the portfolio's
webhook-security pattern.

## Data privacy / PII

- The only PII this system handles is the delivery destination
  (`to_email`) and whatever the target company's public web presence
  contains (which, by definition of "competitor research," is already
  public). No PII is intentionally extracted about individuals; the
  extraction prompt is scoped to company-level facts.
- Fetched page content is stored in-memory during processing and only a
  size-capped excerpt / the model's structured summary is persisted —
  full raw page HTML is never written to the database.

## Rate limiting

Not implemented at the application layer in this version — see
**Limitations**. `MAX_QUERIES_PER_JOB` and `MAX_SOURCES_PER_QUERY` bound
*outbound* API usage per job (cost/abuse control on our side), but there is
no inbound request-rate limiter on the FastAPI endpoints themselves. A
production deployment should add one at the reverse proxy / API gateway
layer (e.g. an Nginx or AWS API Gateway rate limit) rather than in-app.

## Known gaps (honest disclosure)

- No per-caller rate limiting on the API itself.
- No RBAC — a valid `API_KEY` can trigger jobs and both delivery channels;
  there's no separate "read-only" role.
- No audit log beyond the `deliveries` table (which channel/target a report
  was sent to, and whether it succeeded).
