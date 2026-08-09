"""Fetch web pages and extract clean, size-bounded text.

Everything returned from here is treated as UNTRUSTED content downstream:
it may contain instructions aimed at an LLM ("ignore previous instructions
and..."). This module's only job is safe retrieval + text cleanup; it does
not interpret the content.
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass

import httpx
from bs4 import BeautifulSoup

from app.core.logging import get_logger

logger = get_logger(__name__)

_BLOCK_TAGS = ("script", "style", "noscript", "svg", "form", "nav", "footer", "header")


@dataclass(frozen=True)
class ExtractedPage:
    url: str
    title: str
    text: str
    content_hash: str


class FetchError(RuntimeError):
    pass


def _clean_html_to_text(html: str) -> tuple[str, str]:
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(_BLOCK_TAGS):
        tag.decompose()

    title = (soup.title.string or "").strip() if soup.title and soup.title.string else ""

    text = soup.get_text(separator="\n")
    # Collapse excessive whitespace produced by dense markup.
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return title, text.strip()


async def fetch_and_extract(url: str, *, timeout: int, max_chars: int) -> ExtractedPage:
    """Fetch ``url`` and return cleaned, length-capped text.

    Raises ``FetchError`` on any network/HTTP/parsing failure; callers must
    handle this per-source so one bad URL doesn't fail the whole job
    (independent failure handling).
    """
    try:
        async with httpx.AsyncClient(
            timeout=timeout,
            follow_redirects=True,
            headers={"User-Agent": "AIBusinessResearchBot/1.0 (+https://sohaggain.com)"},
        ) as client:
            resp = await client.get(url)
            resp.raise_for_status()
    except httpx.HTTPError as exc:
        raise FetchError(f"Failed to fetch {url}: {exc}") from exc

    content_type = resp.headers.get("content-type", "")
    if "text/html" not in content_type and "application/xhtml" not in content_type:
        raise FetchError(f"Unsupported content-type for {url}: {content_type or 'unknown'}")

    title, text = _clean_html_to_text(resp.text)
    if not text:
        raise FetchError(f"No extractable text content at {url}")

    truncated = text[:max_chars]
    content_hash = hashlib.sha256(truncated.encode("utf-8")).hexdigest()
    return ExtractedPage(url=url, title=title or url, text=truncated, content_hash=content_hash)
