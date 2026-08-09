"""Deliver a finished report as a new page in a Notion database."""
from __future__ import annotations

import httpx

from app.core.logging import get_logger

logger = get_logger(__name__)

NOTION_VERSION = "2022-06-28"
_MAX_BLOCK_TEXT = 2000  # Notion's per-rich-text-block character limit


class NotionDeliveryError(RuntimeError):
    pass


def _markdown_to_paragraph_blocks(markdown: str) -> list[dict]:
    blocks: list[dict] = []
    for raw_line in markdown.split("\n"):
        line = raw_line.strip()
        if not line:
            continue
        text = line[:_MAX_BLOCK_TEXT]
        if line.startswith("## "):
            blocks.append(_heading_block(text[3:], level=2))
        elif line.startswith("# "):
            blocks.append(_heading_block(text[2:], level=1))
        else:
            blocks.append(_paragraph_block(text))
    return blocks


def _paragraph_block(text: str) -> dict:
    return {
        "object": "block",
        "type": "paragraph",
        "paragraph": {"rich_text": [{"type": "text", "text": {"content": text}}]},
    }


def _heading_block(text: str, *, level: int) -> dict:
    key = f"heading_{level}"
    return {"object": "block", "type": key, key: {"rich_text": [{"type": "text", "text": {"content": text}}]}}


class NotionDeliveryService:
    BASE_URL = "https://api.notion.com/v1"

    def __init__(self, *, api_key: str, timeout: int = 15) -> None:
        if not api_key:
            raise NotionDeliveryError("NOTION_API_KEY is not configured")
        self._api_key = api_key
        self._timeout = timeout

    def _headers(self) -> dict:
        return {
            "Authorization": f"Bearer {self._api_key}",
            "Notion-Version": NOTION_VERSION,
            "Content-Type": "application/json",
        }

    def create_report_page(self, *, database_id: str, title: str, markdown: str) -> str:
        if not database_id:
            raise NotionDeliveryError("A Notion parent database id is required")

        payload = {
            "parent": {"database_id": database_id},
            "properties": {"Name": {"title": [{"text": {"content": title[:200]}}]}},
            # Notion caps a single create-page call to 100 blocks; large
            # reports should be appended in subsequent calls (documented
            # limitation, see docs/troubleshooting.md).
            "children": _markdown_to_paragraph_blocks(markdown)[:100],
        }
        try:
            with httpx.Client(timeout=self._timeout) as client:
                resp = client.post(f"{self.BASE_URL}/pages", headers=self._headers(), json=payload)
                resp.raise_for_status()
        except httpx.HTTPError as exc:
            raise NotionDeliveryError(f"Failed to create Notion page: {exc}") from exc

        return resp.json().get("id", "")
