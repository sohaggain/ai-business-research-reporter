# API Documentation

Base URL (local): `http://localhost:8000`

All `/research*` endpoints (except delivery sub-resources use the same guard)
require header `X-API-Key: <API_KEY>` if `API_KEY` is set in the environment.
If `API_KEY` is left blank, auth is disabled (local development only — see
`docs/security.md`).

Interactive docs: `GET /docs` (Swagger UI), `GET /redoc`, `GET /openapi.json`
— all generated automatically by FastAPI from the route/schema definitions.

---

## `POST /research`

Create (or, if identical, return the existing) research job. Runs
asynchronously as a background task.

**Auth**: required

**Request body**

```json
{
  "target_name": "Acme Inc",
  "topic_focus": "pricing and positioning",
  "max_queries": 6
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `target_name` | string | yes | 2–255 chars |
| `topic_focus` | string | no | defaults to "general competitive overview" |
| `max_queries` | int | no | 1–20, defaults to `MAX_QUERIES_PER_JOB` |

**Response** `202 Accepted`

```json
{
  "id": "b1e6...",
  "target_name": "Acme Inc",
  "topic_focus": "pricing and positioning",
  "status": "pending",
  "queries_used": 0,
  "sources_found": 0,
  "sources_extracted": 0,
  "confidence": 0.0,
  "error_message": null,
  "created_at": "2026-08-08T12:00:00Z",
  "updated_at": "2026-08-08T12:00:00Z"
}
```

**Idempotency**: submitting the same `target_name` + `topic_focus` +
`max_queries` again returns the original job (same `id`), not a new one.

**Error responses**
- `401 Unauthorized` — missing/invalid `X-API-Key`
- `422 Unprocessable Entity` — validation error (e.g. `target_name` too short)

---

## `GET /research/{job_id}`

Fetch full job detail, including sources and the report (if completed).

**Auth**: required

**Response** `200 OK` — `JobDetailOut` (adds `sources: []` and `report: {...} | null`
to the base job fields above).

**Errors**: `404 Not Found` if the job doesn't exist.

---

## `GET /research?limit=50`

List recent jobs, newest first. `limit` capped at 200.

**Auth**: required

---

## `GET /research/{job_id}/report/markdown`

Return just the report title + raw Markdown body for a completed job.

**Response** `200 OK`

```json
{"job_id": "b1e6...", "title": "Acme Inc — Competitive Research Report", "markdown": "# ..."}
```

**Errors**: `404 Not Found` if no report exists yet for that job.

---

## `POST /research/{job_id}/deliver/email`

Send the finished report by email.

**Auth**: required

**Request body**

```json
{"to_email": "person@example.com"}
```

**Response** `200 OK` — a `Delivery` record, `status` is `"sent"` or `"failed"`
(failures never raise a 5xx — they are recorded and returned so the caller can
retry or alert).

**Errors**: `409 Conflict` if the job has no completed report yet.

---

## `POST /research/{job_id}/deliver/notion`

Create a new page with the report in a Notion database.

**Auth**: required

**Request body**

```json
{"parent_database_id": "optional-override-of-NOTION_DATABASE_ID"}
```

**Response** `200 OK` — a `Delivery` record; `external_reference` holds the
created Notion page ID on success.

**Errors**: `409 Conflict` if the job has no completed report yet.

---

## `GET /health`

Liveness check, no auth required. Returns `{"status": "ok"}`.
