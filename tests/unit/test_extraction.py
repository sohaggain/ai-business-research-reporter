from __future__ import annotations

import httpx
import pytest
import respx

from app.services.extraction import FetchError, fetch_and_extract


@respx.mock
@pytest.mark.asyncio
async def test_fetch_and_extract_strips_scripts_and_nav():
    html = """
    <html><head><title>Acme Corp</title></head>
    <body>
        <nav>Home | About</nav>
        <script>alert('hi')</script>
        <main><h1>Acme Corp</h1><p>We build widgets for everyone.</p></main>
        <footer>Copyright 2026</footer>
    </body></html>
    """
    respx.get("https://example.com/about").mock(
        return_value=httpx.Response(200, text=html, headers={"content-type": "text/html"})
    )

    page = await fetch_and_extract("https://example.com/about", timeout=5, max_chars=5000)

    assert page.title == "Acme Corp"
    assert "widgets for everyone" in page.text
    assert "alert" not in page.text
    assert "Home | About" not in page.text
    assert page.content_hash


@respx.mock
@pytest.mark.asyncio
async def test_fetch_and_extract_raises_on_http_error():
    respx.get("https://example.com/missing").mock(return_value=httpx.Response(404))

    with pytest.raises(FetchError):
        await fetch_and_extract("https://example.com/missing", timeout=5, max_chars=5000)


@respx.mock
@pytest.mark.asyncio
async def test_fetch_and_extract_rejects_non_html():
    respx.get("https://example.com/file.json").mock(
        return_value=httpx.Response(200, json={"a": 1}, headers={"content-type": "application/json"})
    )

    with pytest.raises(FetchError):
        await fetch_and_extract("https://example.com/file.json", timeout=5, max_chars=5000)


@respx.mock
@pytest.mark.asyncio
async def test_fetch_and_extract_truncates_to_max_chars():
    html = f"<html><body><p>{'a' * 20000}</p></body></html>"
    respx.get("https://example.com/big").mock(
        return_value=httpx.Response(200, text=html, headers={"content-type": "text/html"})
    )

    page = await fetch_and_extract("https://example.com/big", timeout=5, max_chars=100)

    assert len(page.text) <= 100
