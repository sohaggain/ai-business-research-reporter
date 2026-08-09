"""API authentication.

A single static API key is used (appropriate for an internal/automation
tool triggered by n8n, cron, or a small team — see docs/security.md for
why this was chosen over full OAuth/JWT for this project's scope, and what
would change if this became a multi-tenant SaaS).
"""
from __future__ import annotations

import hmac

from fastapi import Header, HTTPException, status

from app.config import get_settings


def require_api_key(x_api_key: str = Header(default="")) -> None:
    settings = get_settings()
    if not settings.api_key:
        # No key configured -> auth disabled (local dev only). Documented
        # loudly in docs/security.md; production deployments MUST set one.
        return
    if not x_api_key or not hmac.compare_digest(x_api_key, settings.api_key):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or missing API key")
