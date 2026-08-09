from __future__ import annotations

import pytest
from fastapi import HTTPException

from app.config import Settings
from app.core import security


def test_require_api_key_allows_when_no_key_configured(monkeypatch):
    monkeypatch.setattr(security, "get_settings", lambda: Settings(api_key=""))
    security.require_api_key(x_api_key="")  # should not raise


def test_require_api_key_rejects_missing_key(monkeypatch):
    monkeypatch.setattr(security, "get_settings", lambda: Settings(api_key="secret123"))
    with pytest.raises(HTTPException) as exc_info:
        security.require_api_key(x_api_key="")
    assert exc_info.value.status_code == 401


def test_require_api_key_rejects_wrong_key(monkeypatch):
    monkeypatch.setattr(security, "get_settings", lambda: Settings(api_key="secret123"))
    with pytest.raises(HTTPException):
        security.require_api_key(x_api_key="wrong")


def test_require_api_key_accepts_correct_key(monkeypatch):
    monkeypatch.setattr(security, "get_settings", lambda: Settings(api_key="secret123"))
    security.require_api_key(x_api_key="secret123")  # should not raise
