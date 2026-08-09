#!/usr/bin/env bash
# Run the API locally with auto-reload for development.
set -euo pipefail

cd "$(dirname "$0")/.."

if [ ! -f .env ]; then
  echo "No .env found — copying .env.example. Fill in your API keys before running real jobs."
  cp .env.example .env
fi

export PYTHONPATH="src"
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000 --app-dir src
