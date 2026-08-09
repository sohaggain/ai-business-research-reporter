from __future__ import annotations

from app.services.orchestrator import _build_query_plan, compute_request_hash


def test_build_query_plan_respects_cap():
    plan = _build_query_plan("Acme Inc", "pricing and positioning", cap=3)
    assert len(plan) == 3
    assert all("Acme Inc" in q for q in plan)


def test_build_query_plan_is_deduped():
    plan = _build_query_plan("Acme", "overview", cap=10)
    assert len(plan) == len(set(plan))


def test_compute_request_hash_is_deterministic_and_case_insensitive():
    h1 = compute_request_hash("Acme Inc", "Pricing", 6)
    h2 = compute_request_hash("acme inc", "pricing", 6)
    assert h1 == h2


def test_compute_request_hash_differs_for_different_targets():
    h1 = compute_request_hash("Acme Inc", "pricing", 6)
    h2 = compute_request_hash("Globex Inc", "pricing", 6)
    assert h1 != h2
