"""Web search provider abstraction.

The orchestrator depends only on ``SearchProvider`` so the underlying API
(Tavily, SerpAPI, ...) is swappable via ``SEARCH_PROVIDER`` in the
environment without touching business logic.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

import httpx

from app.config import Settings
from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass(frozen=True)
class SearchResult:
    url: str
    title: str
    snippet: str


class SearchProviderError(RuntimeError):
    """Raised when the underlying search API fails or is misconfigured."""


class SearchProvider(ABC):
    @abstractmethod
    async def search(self, query: str, max_results: int) -> list[SearchResult]:
        """Return up to ``max_results`` search results for ``query``."""


class TavilySearchProvider(SearchProvider):
    """https://docs.tavily.com — AI-native search API."""

    BASE_URL = "https://api.tavily.com/search"

    def __init__(self, api_key: str, timeout: int = 15) -> None:
        if not api_key:
            raise SearchProviderError("TAVILY_API_KEY is not configured")
        self._api_key = api_key
        self._timeout = timeout

    async def search(self, query: str, max_results: int) -> list[SearchResult]:
        payload = {
            "api_key": self._api_key,
            "query": query,
            "max_results": max_results,
            "search_depth": "basic",
        }
        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                resp = await client.post(self.BASE_URL, json=payload)
                resp.raise_for_status()
        except httpx.HTTPError as exc:
            raise SearchProviderError(f"Tavily search failed: {exc}") from exc

        data = resp.json()
        results = []
        for item in data.get("results", [])[:max_results]:
            results.append(
                SearchResult(
                    url=item.get("url", ""),
                    title=item.get("title", ""),
                    snippet=item.get("content", ""),
                )
            )
        return results


class SerpApiSearchProvider(SearchProvider):
    """https://serpapi.com — Google-results-as-a-service."""

    BASE_URL = "https://serpapi.com/search"

    def __init__(self, api_key: str, timeout: int = 15) -> None:
        if not api_key:
            raise SearchProviderError("SERPAPI_API_KEY is not configured")
        self._api_key = api_key
        self._timeout = timeout

    async def search(self, query: str, max_results: int) -> list[SearchResult]:
        params = {"q": query, "api_key": self._api_key, "num": max_results, "engine": "google"}
        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                resp = await client.get(self.BASE_URL, params=params)
                resp.raise_for_status()
        except httpx.HTTPError as exc:
            raise SearchProviderError(f"SerpAPI search failed: {exc}") from exc

        data = resp.json()
        results = []
        for item in data.get("organic_results", [])[:max_results]:
            results.append(
                SearchResult(
                    url=item.get("link", ""),
                    title=item.get("title", ""),
                    snippet=item.get("snippet", ""),
                )
            )
        return results


class MockSearchProvider(SearchProvider):
    """Deterministic offline provider used for local dev/tests without API keys."""

    async def search(self, query: str, max_results: int) -> list[SearchResult]:
        logger.warning("Using MockSearchProvider — no real search results (query=%r)", query)
        return [
            SearchResult(
                url=f"https://example.com/mock-result?q={i}",
                title=f"Mock result {i} for '{query}'",
                snippet=f"Placeholder snippet for query '{query}', result {i}.",
            )
            for i in range(1, max_results + 1)
        ]


def get_search_provider(settings: Settings) -> SearchProvider:
    if settings.search_provider == "tavily":
        return TavilySearchProvider(settings.tavily_api_key, settings.fetch_timeout_seconds)
    if settings.search_provider == "serpapi":
        return SerpApiSearchProvider(settings.serpapi_api_key, settings.fetch_timeout_seconds)
    return MockSearchProvider()
