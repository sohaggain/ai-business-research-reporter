# Contributing

This is a portfolio project, but it's written to real engineering
standards and welcomes issues/PRs.

## Development setup

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

## Before opening a PR

```bash
ruff check src tests   # must pass with zero errors
pytest -v              # must pass with zero failures
```

## Code style

- Type hints on all function signatures.
- Docstrings on modules and non-trivial functions explaining *why*, not
  just *what*.
- No secrets, hardcoded credentials, or real API keys in code, tests, or
  commit history.
- New side-effecting integrations (a new delivery channel, a new search
  provider) should follow the existing pattern: a small class with a
  narrow interface, a custom exception type, and independent failure
  handling from everything else in the pipeline.
- Any change to LLM-facing prompts or schemas should include a test that
  exercises the new/changed validation path.

## Commit messages

Short, imperative subject line (`Add SerpAPI fallback for search`), body
explaining reasoning if the change isn't self-evident from the diff.
