from __future__ import annotations

import pytest

from app.services.analysis import AnalysisError, _extract_json_object


def test_extract_json_object_plain():
    raw = '{"summary": "ok", "confidence": 0.5}'
    assert _extract_json_object(raw) == {"summary": "ok", "confidence": 0.5}


def test_extract_json_object_with_markdown_fence():
    raw = '```json\n{"summary": "ok", "confidence": 0.5}\n```'
    assert _extract_json_object(raw) == {"summary": "ok", "confidence": 0.5}


def test_extract_json_object_with_preamble_text():
    raw = 'Sure, here is the JSON:\n{"summary": "ok", "confidence": 0.5}\nHope that helps!'
    assert _extract_json_object(raw) == {"summary": "ok", "confidence": 0.5}


def test_extract_json_object_raises_on_no_json():
    with pytest.raises(AnalysisError):
        _extract_json_object("I cannot help with that.")
