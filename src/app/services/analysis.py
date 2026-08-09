"""LLM-backed analysis: per-source fact extraction and report synthesis.

Trust boundary: every LLM response is JSON-parsed and validated through a
Pydantic schema (schemas.SourceFacts / schemas.SynthesizedReport) before it
is used for anything. If parsing/validation fails, ``AnalysisError`` is
raised and the caller fails closed (routes to NEEDS_REVIEW) rather than
guessing at malformed output.
"""
from __future__ import annotations

import json

from anthropic import Anthropic, APIError
from pydantic import ValidationError

from app.core.logging import get_logger
from app.prompts.extraction_prompt import SYSTEM_PROMPT as EXTRACTION_SYSTEM_PROMPT
from app.prompts.extraction_prompt import build_extraction_prompt
from app.prompts.report_prompt import SYSTEM_PROMPT as REPORT_SYSTEM_PROMPT
from app.prompts.report_prompt import build_report_prompt
from app.schemas import SourceFacts, SynthesizedReport

logger = get_logger(__name__)


class AnalysisError(RuntimeError):
    """Raised when the LLM call fails or its output fails schema validation."""


def _extract_json_object(raw_text: str) -> dict:
    """Best-effort recovery of a JSON object even if the model added stray
    text around it (models occasionally ignore the "no preamble" instruction).
    Still fails loudly if no valid JSON object can be found — we never
    regex-guess field values out of prose.
    """
    text = raw_text.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.startswith("json"):
            text = text[4:]
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end < start:
        raise AnalysisError("Model response did not contain a JSON object")
    try:
        return json.loads(text[start : end + 1])
    except json.JSONDecodeError as exc:
        raise AnalysisError(f"Model response was not valid JSON: {exc}") from exc


class AnalysisService:
    def __init__(self, api_key: str, model: str) -> None:
        if not api_key:
            raise AnalysisError("ANTHROPIC_API_KEY is not configured")
        self._client = Anthropic(api_key=api_key)
        self._model = model

    def extract_source_facts(
        self, *, target_name: str, topic_focus: str, url: str, title: str, page_text: str
    ) -> SourceFacts:
        prompt = build_extraction_prompt(
            target_name=target_name, topic_focus=topic_focus, url=url, title=title, page_text=page_text
        )
        raw = self._call(system=EXTRACTION_SYSTEM_PROMPT, user=prompt, max_tokens=1024)
        data = _extract_json_object(raw)
        try:
            return SourceFacts.model_validate(data)
        except ValidationError as exc:
            raise AnalysisError(f"SourceFacts validation failed for {url}: {exc}") from exc

    def synthesize_report(
        self, *, target_name: str, topic_focus: str, facts_by_source: list[dict]
    ) -> SynthesizedReport:
        facts_json = json.dumps(facts_by_source, ensure_ascii=False)
        prompt = build_report_prompt(target_name=target_name, topic_focus=topic_focus, facts_json=facts_json)
        raw = self._call(system=REPORT_SYSTEM_PROMPT, user=prompt, max_tokens=3000)
        data = _extract_json_object(raw)
        try:
            return SynthesizedReport.model_validate(data)
        except ValidationError as exc:
            raise AnalysisError(f"SynthesizedReport validation failed: {exc}") from exc

    def _call(self, *, system: str, user: str, max_tokens: int) -> str:
        try:
            response = self._client.messages.create(
                model=self._model,
                max_tokens=max_tokens,
                system=system,
                messages=[{"role": "user", "content": user}],
            )
        except APIError as exc:
            raise AnalysisError(f"Anthropic API call failed: {exc}") from exc

        text_parts = [block.text for block in response.content if getattr(block, "type", None) == "text"]
        if not text_parts:
            raise AnalysisError("Anthropic response contained no text content")
        return "".join(text_parts)
