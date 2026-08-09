# Changelog

All notable changes to this project are documented here.
Format loosely based on [Keep a Changelog](https://keepachangelog.com/).

## [1.0.0] — 2026-08-09

### Added
- Initial release: full Search → Extract → Analyze → Report pipeline.
- Pluggable search providers: Tavily, SerpAPI, and a Mock provider for
  credential-free local development.
- Web page fetch + clean-text extraction with size caps.
- Claude-backed per-source fact extraction and report synthesis, both
  enforced through Pydantic schemas (LLM trust boundary).
- Idempotent job creation via request hashing.
- Email (SMTP) and Notion delivery channels, logged independently.
- Full test suite (32 tests: unit + integration), ruff-clean.
- Docker/docker-compose, GitHub Actions CI, full `docs/` set.

### Fixed
- Per-job source deduplication was checking for existing content hashes via
  a DB query that could not see uncommitted rows from earlier in the same
  loop iteration (session uses `autoflush=False`), causing a unique
  constraint violation when a search returned pages with identical
  extracted content. Fixed with in-process hash tracking for the duration
  of a job run; the DB constraint remains as a defense-in-depth backstop.
