from __future__ import annotations

import json
import re

import httpx
import pytest
import respx

from app.models import JobStatus
from app.services import analysis as analysis_module


class _FakeTextBlock:
    def __init__(self, text: str) -> None:
        self.type = "text"
        self.text = text


class _FakeResponse:
    def __init__(self, text: str) -> None:
        self.content = [_FakeTextBlock(text)]


class FakeAnthropicClient:
    """Stand-in for anthropic.Anthropic — returns canned, schema-valid JSON
    depending on which prompt (extraction vs synthesis) was sent."""

    def __init__(self, *args, **kwargs) -> None:
        self.messages = self

    def create(self, *, model, max_tokens, system, messages):  # noqa: A002
        user_content = messages[0]["content"]
        if "Extract structured facts" in user_content:
            payload = {
                "summary": "Acme sells cloud CRM software for small businesses.",
                "products_or_services": ["CRM", "Email automation"],
                "pricing_signals": ["Plans start at $49/month"],
                "strengths": ["Easy onboarding"],
                "weaknesses": ["Limited reporting"],
                "notable_facts": ["Founded in 2018"],
                "confidence": 0.85,
            }
        else:
            payload = {
                "title": "Acme Inc — Competitive Research Report",
                "executive_summary": "Acme is a small-business CRM vendor with competitive pricing.",
                "sections": [
                    {
                        "heading": "Overview",
                        "body": "Acme sells cloud CRM software targeted at small businesses.",
                        "citation_urls": ["https://example.com/mock-result?q=1"],
                    }
                ],
                "overall_confidence": 0.8,
            }
        return _FakeResponse(json.dumps(payload))


@pytest.fixture(autouse=True)
def _patch_anthropic(monkeypatch):
    monkeypatch.setattr(analysis_module, "Anthropic", FakeAnthropicClient)


@respx.mock
def test_create_and_complete_research_job(client):
    respx.get(re.compile(r"https://example\.com/mock-result.*")).mock(
        return_value=httpx.Response(
            200,
            text="<html><head><title>Acme</title></head><body><p>Acme sells CRM software.</p></body></html>",
            headers={"content-type": "text/html"},
        )
    )

    create_resp = client.post("/research", json={"target_name": "Acme Inc", "topic_focus": "pricing"})
    assert create_resp.status_code == 202
    job = create_resp.json()
    assert job["target_name"] == "Acme Inc"

    detail_resp = client.get(f"/research/{job['id']}")
    assert detail_resp.status_code == 200
    detail = detail_resp.json()

    assert detail["status"] == JobStatus.COMPLETED.value
    assert detail["report"] is not None
    assert "Acme" in detail["report"]["title"]
    assert detail["sources_extracted"] > 0


@respx.mock
def test_duplicate_request_is_idempotent(client):
    respx.get(re.compile(r"https://example\.com/mock-result.*")).mock(
        return_value=httpx.Response(
            200,
            text="<html><head><title>Acme</title></head><body><p>Acme sells CRM software.</p></body></html>",
            headers={"content-type": "text/html"},
        )
    )

    first = client.post("/research", json={"target_name": "Acme Inc", "topic_focus": "pricing"})
    second = client.post("/research", json={"target_name": "Acme Inc", "topic_focus": "pricing"})

    assert first.json()["id"] == second.json()["id"]


def test_get_unknown_job_returns_404(client):
    resp = client.get("/research/does-not-exist")
    assert resp.status_code == 404


def test_create_research_job_validates_input(client):
    resp = client.post("/research", json={"target_name": "A"})  # too short
    assert resp.status_code == 422
